# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — outcomes and numbers of the improvement score
"""Score cohorts whose numbers follow from the definitions, one rule of the decision at a time."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from fractions import Fraction
from itertools import pairwise
from typing import Any

import pytest

from improvement_documents import (
    ALTERNATIVES,
    SOUND,
    changed,
    cohort,
    eligible,
    encode,
    excluded,
    of_values,
)
from probantia_experiments._secondary_estimates import split_mix
from probantia_experiments.improvement import score

PRECEDENCE = [
    "incomplete_enrolment",
    "insufficient_support",
    "practically_established",
    "insufficient_precision",
    "detected_below_margin",
    "not_detected",
]
#: Published quantiles at 0.95 and at 0.975, to three decimals, by the number of epochs.
PUBLISHED = {
    2: (6.314, 12.706),
    3: (2.920, 4.303),
    9: (1.860, 2.306),
    25: (1.711, 2.064),
    31: (1.697, 2.042),
}


def scored(document: Any) -> Any:
    """Return the whole score of a document."""
    return score(encode(document))


def primary(document: Any) -> Any:
    """Return the primary result of a document."""
    return scored(document)["primary"]


def spread(centre: str, distance: str, epochs: int = 24, **rule: Any) -> Any:
    """Return a cohort whose epochs lie in turn above and below a centre."""
    values = [Fraction(centre) + (-1) ** at * Fraction(distance) for at in range(epochs)]
    return of_values(*(f"{float(value):.6f}" for value in values), **rule)


@pytest.mark.parametrize(
    ("document", "outcome", "conditions"),
    [
        (spread("0.1", "0.05", complete=False), 0, (True, False, True, False, True)),
        (spread("0.1", "0.05", minimum_epochs=25), 1, (False, True, True, False, True)),
        (of_values("0.1"), 1, (False, True, None, None, None)),
        (of_values(), 1, (False, True, None, None, None)),
        (of_values(complete=False), 0, (True, True, None, None, None)),
        (spread("0.1", "0.05"), 2, (False, False, True, False, True)),
        (spread("0.3", "0.3"), 2, (False, False, True, True, True)),
        (spread("0.12", "0.3"), 3, (False, False, False, True, True)),
        (spread("0", "0.3"), 3, (False, False, False, True, False)),
        (spread("0.03", "0.05"), 4, (False, False, False, False, True)),
        (spread("0.01", "0.05"), 5, (False, False, False, False, False)),
        (spread("0", "0.05"), 5, (False, False, False, False, False)),
        (spread("-0.1", "0.05"), 5, (False, False, False, False, False)),
    ],
)
def test_the_first_condition_decides_and_all_are_stated(
    document: Any, outcome: int, conditions: tuple[bool | None, ...]
) -> None:
    """Give the first outcome that applies and show the conditions that it leaves unsaid."""
    found = primary(document)
    assert found["precedence"] == PRECEDENCE
    assert found["outcome"] == PRECEDENCE[outcome]
    assert found["conditions"] == dict(
        zip(
            [
                "enrolment_incomplete",
                "support_below_minimum",
                "every_lower_bound_above_margin",
                "failed_precision",
                "every_lower_bound_above_zero",
            ],
            conditions,
            strict=True,
        )
    )


@pytest.mark.parametrize("epochs", PUBLISHED)
def test_the_bound_and_the_width_follow_from_the_epochs(epochs: int) -> None:
    """Compute both from the published quantiles and the spread of the epochs, not of the blocks."""
    values = [0.07 + 0.01 * (at % 3) for at in range(epochs)]
    blocks = [
        [
            eligible(f"block-{at}", f"{value + d:.4f}", f"{value - d:.4f}")
            for at, d in enumerate((0, 0.02, 0.05))
        ]
        for value in values
    ]
    found = primary(cohort(blocks))
    error = statistics.stdev(values) / math.sqrt(epochs)
    for component in found["components"].values():
        assert float(component["mean"]) == pytest.approx(statistics.fmean(values), rel=1e-12)
        assert float(component["sd"]) == pytest.approx(statistics.stdev(values), rel=1e-12)
        bound = statistics.fmean(values) - PUBLISHED[epochs][0] * error
        assert float(component["lower_bound"]) == pytest.approx(bound, abs=6e-4 * error)
        width = 2 * PUBLISHED[epochs][1] * error
        assert float(component["width"]) == pytest.approx(width, abs=2e-3 * error)
    assert found["inference"] == {"unit": "epoch", "k": epochs, "degrees_of_freedom": epochs - 1}


def test_the_level_of_the_interval_is_not_that_of_the_bound() -> None:
    """Take 0.995 for a two-sided interval of 0.99 and 0.99 for a bound with an error of 0.01."""
    found = primary(spread("0.1", "0.03", interval_level="0.99", alpha="0.01"))
    component = found["components"]["constant"]
    error = float(component["sd"]) / math.sqrt(24)
    assert float(component["width"]) / error == pytest.approx(2 * 2.807, abs=1e-3)
    distance = float(component["mean"]) - float(component["lower_bound"])
    assert distance / error == pytest.approx(2.500, abs=6e-4)


def test_arms_blocks_and_epochs_count_equally() -> None:
    """Average the arms first, then the blocks, then the epochs, whatever their number of blocks."""
    found = primary(
        cohort(
            [
                [eligible("a", "1", "3"), eligible("b", "4", "6"), eligible("c", "0", "10")],
                [eligible("a", "0", "1")],
                [eligible("a", "1", "1", apart={"trend": "7"})],
            ]
        )
    )
    means = {name: float(one["mean"]) for name, one in found["components"].items()}
    assert means == {"constant": 5.5 / 3, "trend": 11.5 / 3, "last_value": 5.5 / 3}


@pytest.mark.parametrize("weak", ALTERNATIVES)
@pytest.mark.parametrize(("value", "outcome"), [("0.01", 4), ("-0.01", 5)])
def test_one_weak_alternative_is_enough(weak: str, value: str, outcome: int) -> None:
    """Require every alternative to pass, whichever of the three does not."""
    blocks = [[eligible("block-1", "0.1", "0.1", apart={weak: value})] for _ in range(4)]
    found = primary(cohort(blocks))
    assert found["outcome"] == PRECEDENCE[outcome]
    margins = {n: c["relations"]["lower_bound_to_margin"] for n, c in found["components"].items()}
    assert margins == {name: "below" if name == weak else "above" for name in ALTERNATIVES}


@pytest.mark.parametrize("wide", ALTERNATIVES)
def test_one_wide_interval_is_enough(wide: str) -> None:
    """Fail the precision when any of the three intervals is too wide."""
    blocks = [
        [eligible("block-1", "0.01", "0.01", apart={wide: value})]
        for value in ("0.3", "-0.3", "0.3", "-0.3")
    ]
    found = primary(cohort(blocks))
    assert found["outcome"] == "insufficient_precision"
    assert found["conditions"]["failed_precision"] is True


@pytest.mark.parametrize(
    ("value", "margin", "relation"),
    [
        # Both edges of the band are part of it: these margins lie exactly 1e-12 beside one half.
        ("0.5", "0.499999999999", "within"),
        ("0.5", "0.500000000001", "within"),
        ("0.5", "0.4999999999989", "above"),
        ("0.5", "0.5000000000011", "below"),
        ("0.03", "0.03", "within"),
        # The band grows with a threshold above one and not with one below it.
        ("2.0000000000015", "2", "within"),
        ("2.0000000000025", "2", "above"),
        ("1.9999999999985", "2", "within"),
        ("1.9999999999975", "2", "below"),
        ("0.2500000000005", "0.25", "within"),
        ("0.2500000000015", "0.25", "above"),
    ],
)
def test_a_bound_beside_the_margin(value: str, margin: str, relation: str) -> None:
    """Call a bound within when it lies in the band, whose edges belong to it."""
    found = primary(of_values(*[value] * 3, margin=margin))
    assert found["components"]["constant"]["relations"]["lower_bound_to_margin"] == relation
    established = found["outcome"] == "practically_established"
    assert established == (relation == "above")


@pytest.mark.parametrize(
    ("value", "relation", "outcome"),
    [
        ("0.000000000002", "above", "detected_below_margin"),
        ("0.0000000000005", "within", "not_detected"),
        ("0", "within", "not_detected"),
        ("-0.0000000000005", "within", "not_detected"),
        ("-0.000000000002", "below", "not_detected"),
    ],
)
def test_a_bound_beside_zero(value: str, relation: str, outcome: str) -> None:
    """Detect nothing from a bound that rounding could move over zero."""
    found = primary(of_values(*[value] * 3))
    assert found["components"]["trend"]["relations"]["lower_bound_to_zero"] == relation
    assert found["outcome"] == outcome


def test_a_width_beside_the_maximum() -> None:
    """Judge the width with the same band; a width of nothing is within a maximum of 1e-12."""
    for maximum, relation in (("0.000000000001", "within"), ("0.0000000000011", "below")):
        found = primary(of_values("0.1", "0.1", "0.1", maximum_width=maximum))
        assert found["components"]["last_value"]["relations"]["width_to_maximum"] == relation
    width = primary(spread("0.1", "0.05"))["components"]["last_value"]["width"]
    for added, relation in (
        (-2e-12, "above"),
        (-5e-13, "within"),
        (5e-13, "within"),
        (2e-12, "below"),
    ):
        found = primary(spread("0.1", "0.05", maximum_width=f"{float(width) + added:.15f}"))
        assert found["components"]["last_value"]["relations"]["width_to_maximum"] == relation
        assert found["conditions"]["failed_precision"] == (relation == "above")


def test_epochs_without_enough_blocks_are_counted_and_named() -> None:
    """Leave an epoch out below the minimum, keep one at the minimum, and say what is missing."""
    one, two, lost = eligible("a", "0.1", "0.1"), eligible("b", "0.3", "0.3"), excluded("c", "lost")
    found = primary(
        cohort(
            [[one, two], [one, lost], [two, lost, one], [], [excluded("a")]],
            minimum_eligible_blocks=2,
            minimum_epochs=2,
        )
    )
    assert found["counts"] == {
        "epochs_enrolled": 5,
        "epochs_eligible": 2,
        "blocks_enrolled": 8,
        "blocks_eligible": 5,
        "blocks_included": 4,
    }
    assert found["excluded"] == {
        "epochs": [
            {"epoch_id": "epoch-2", "eligible_blocks": 1},
            {"epoch_id": "epoch-4", "eligible_blocks": 0},
            {"epoch_id": "epoch-5", "eligible_blocks": 0},
        ],
        "blocks": [
            {"epoch_id": "epoch-2", "block_id": "c", "reason": "lost"},
            {"epoch_id": "epoch-3", "block_id": "c", "reason": "lost"},
            {"epoch_id": "epoch-5", "block_id": "a", "reason": "reading_failed"},
        ],
    }
    assert found["inference"]["k"] == 2
    assert float(found["components"]["constant"]["mean"]) == 0.2


def test_support_is_counted_in_epochs() -> None:
    """Decide with the minimum of epochs and not with one fewer, however many blocks there are."""
    blocks = [eligible(f"block-{at}", "0.1", "0.1") for at in range(9)]
    assert primary(cohort([blocks] * 3))["outcome"] == "practically_established"
    few = primary(cohort([blocks] * 2))
    assert few["outcome"] == "insufficient_support"
    assert few["counts"]["blocks_included"] == 18
    assert few["components"] is not None and few["inference"]["degrees_of_freedom"] == 1
    # An epoch that is enrolled and has no eligible block adds nothing to the support.
    empty = primary(cohort([blocks, blocks, [excluded("block-0")]]))
    assert empty["counts"]["epochs_enrolled"] == 3
    assert empty["outcome"] == "insufficient_support"


def test_one_epoch_has_no_bound() -> None:
    """Return no component from an epoch without a second one to compare it with."""
    found = primary(of_values("0.1"))
    assert found["components"] is None
    assert found["inference"] == {"unit": "epoch", "k": 1, "degrees_of_freedom": None}


@pytest.mark.parametrize(
    ("value", "number", "shown"),
    [
        ("0.1234567890125", "0.1234567890125", "0.123456789012"),
        ("0.1234567890135", "0.1234567890135", "0.123456789014"),
        ("0.00000012", "1.2e-07", "0.00000012"),
        ("123456789012345", "123456789012345.0", "123456789012000"),
        ("-2.500", "-2.5", "-2.5"),
        ("0.000", "0.0", "0"),
        ("0.1000000000000000055511151231257827021181583404541015625"[:42], "0.1", "0.1"),
    ],
)
def test_numbers_are_exact_texts_with_copies_to_read(value: str, number: str, shown: str) -> None:
    """Write the shortest text of the number and beside it twelve digits, half to even."""
    component = primary(of_values(value, value))["components"]["constant"]
    assert (component["mean"], component["display"]["mean"]) == (number, shown)
    assert (component["sd"], component["width"], component["lower_bound"]) == ("0.0", "0.0", number)


def test_the_digests_bind_the_document_and_the_result() -> None:
    """State what the document states and give another document another digest."""
    found = scored(SOUND)
    first = found["primary"]
    assert first["registration_sha256"] == "1" * 64 and first["planning_sha256"] == "2" * 64
    assert first["rule"] == SOUND["rule"]
    other = scored(changed(SOUND, {("planning_sha256",): "3" * 64}))
    for name in ("cohort_sha256", "projection_sha256"):
        assert first[name] != other["primary"][name]
    assert found["primary_sha256"] != other["primary_sha256"]
    for estimate in found["secondary"].values():
        assert estimate["primary_sha256"] == found["primary_sha256"]
        assert estimate["projection_sha256"] == first["projection_sha256"]


def test_each_digest_covers_what_it_is_for() -> None:
    """Compute both without the package: one of the whole result, one of its decisions alone."""

    def digest(value: Any) -> str:
        text = json.dumps(value, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(text.encode("ascii")).hexdigest()

    for document in (SOUND, of_values("0.1")):
        found = scored(document)
        first = found["primary"]
        assert found["primary_sha256"] == digest(first)
        decided = {name: one["relations"] for name, one in (first["components"] or {}).items()}
        projection = {**first, "components": decided or None}
        assert projection.pop("projection_sha256") == digest(projection)


def test_the_streams_of_the_generator_are_the_published_ones() -> None:
    """Repeat the first numbers that the reference code of SplitMix64 gives for one seed."""
    stream = split_mix(1234567)
    assert [next(stream) for _ in range(5)] == [
        6457827717110365317,
        3203168211198807973,
        9817491932198370423,
        4593380528125082431,
        16408922859458223821,
    ]


def test_the_bootstrap_draws_whole_epochs() -> None:
    """Repeat the resamples with a second program: the same draws for every alternative."""
    values = [0.0142, 0.0427, 0.0209, 0.0931, 0.0373, 0.0712, 0.0541, 0.0165]
    document = cohort(
        [[eligible("a", f"{v:.4f}", f"{v:.4f}", apart={"trend": f"{v / 2:.5f}"})] for v in values],
        interval_level="0.80",
    )
    found = scored(document)["secondary"]["epoch_bootstrap"]
    state, means = 8128, []
    for _ in range(4000):
        drawn = []
        for _ in values:
            state = (state + 0x9E3779B97F4A7C15) % 2**64
            z = (state ^ state >> 30) * 0xBF58476D1CE4E5B9 % 2**64
            z = (z ^ z >> 27) * 0x94D049BB133111EB % 2**64
            drawn.append(values[(z ^ z >> 31) % len(values)])
        means.append(math.fsum(drawn) / len(values))
    means.sort()
    # An interval of 0.80 leaves 400 of the 4000 means on each side. In binary numbers the share is
    # a little less than 400; the means beside the ends differ, so that one too few or one too many
    # would show.
    assert means[399] < means[400] < means[401] and means[3598] < means[3599] < means[3600]
    for name, share in (("constant", 1), ("trend", 0.5)):
        estimate = {key: float(value) for key, value in found["estimates"][name].items()}
        assert estimate["estimate"] == pytest.approx(statistics.fmean(values) * share, rel=1e-12)
        assert estimate["lower"] == pytest.approx(means[400] * share, rel=1e-12)
        assert estimate["upper"] == pytest.approx(means[3599] * share, rel=1e-12)
    assert (found["resamples"], found["seed"]) == (4000, 8128)
    assert (found["epochs"], found["blocks"]) == (8, 8)


@pytest.mark.parametrize(
    ("epochs", "between", "within", "cut"),
    [
        # Means 2 and 7: mean squares 25 and 5 with two blocks in each epoch.
        ([["1", "3"], ["5", "9"]], 10.0, 5.0, False),
        # Mean squares 50/3 and 2 with 4/3 effective blocks in an epoch.
        ([["1", "3"], ["7"]], 11.0, 2.0, False),
        ([["0", "4"], ["1", "3"]], 0.0, 5.0, True),
        # A quarter below zero is cut as well.
        ([["0", "1"], ["0", "1"]], 0.0, 0.5, True),
        ([["2", "2"], ["2", "2"]], 0.0, 0.0, False),
    ],
)
def test_the_random_effects_split_the_variance(
    epochs: list[list[str]], between: float, within: float, cut: bool
) -> None:
    """Work out the analysis of variance by hand, also for epochs of different size."""
    document = cohort(
        [[eligible(f"b{at}", v, v) for at, v in enumerate(blocks)] for blocks in epochs]
    )
    found = scored(document)
    for name in ALTERNATIVES:
        assert found["secondary"]["epoch_random_effects"]["estimates"][name] == {
            "estimate": found["primary"]["components"][name]["mean"],
            "variance_between_epochs": repr(between),
            "variance_within_epochs": repr(within),
            "negative_variance_cut_to_zero": cut,
        }


def test_pooling_over_samples_can_contradict_and_changes_nothing() -> None:
    """Weight by samples, also in an epoch that is left out, and keep the primary result."""
    epoch = [
        eligible("a", "0.8", "-0.5", samples=(5, 25)),
        eligible("b", "0.8", "-0.5", samples=(5, 25)),
    ]
    alone = [eligible("a", "0.6", "0.6", samples=(30, 50))]
    document = cohort([epoch, epoch, epoch, alone, [excluded("a")]], minimum_eligible_blocks=2)
    found = scored(document)
    assert found["primary"]["outcome"] == "practically_established"
    pooled = found["secondary"]["pooled_samples"]
    assert (pooled["epochs"], pooled["blocks"], pooled["status"]) == (4, 7, "completed")
    # Six blocks of 5 x 0.8 - 25 x 0.5 and one of 80 x 0.6, over 260 samples.
    assert pooled["estimates"]["constant"] == {"estimate": repr(float(Fraction(-3, 260)))}
    without = changed(
        document,
        {("epochs", at, "blocks", 0, "samples"): None for at in range(4)},
    )
    again = scored(without)
    assert again["secondary"]["pooled_samples"]["failure"] == "sample_counts_not_supplied"
    for name in ("components", "conditions", "outcome", "counts", "excluded"):
        assert again["primary"][name] == found["primary"][name]


def test_a_secondary_estimate_fails_in_one_closed_word() -> None:
    """Say why there is no estimate, with its denominators, and leave the primary result alone."""

    def failures(document: Any) -> dict[str, tuple[Any, ...]]:
        return {
            method: (one["status"], one["failure"], one["estimates"], one["epochs"], one["blocks"])
            for method, one in scored(document)["secondary"].items()
            if one["status"] == "failed"
        }

    assert failures(SOUND) == {}
    assert failures(of_values("1", "2")) == {
        "epoch_random_effects": ("failed", "one_block_per_epoch", None, 2, 2),
        "pooled_samples": ("failed", "sample_counts_not_supplied", None, 2, 2),
    }
    assert failures(of_values("1")) == {
        "epoch_bootstrap": ("failed", "insufficient_support", None, 1, 1),
        "epoch_random_effects": ("failed", "insufficient_support", None, 1, 1),
        "pooled_samples": ("failed", "sample_counts_not_supplied", None, 1, 1),
    }
    assert failures(cohort([[excluded("a")], []])) == {
        "epoch_bootstrap": ("failed", "insufficient_support", None, 0, 0),
        "epoch_random_effects": ("failed", "insufficient_support", None, 0, 0),
        "pooled_samples": ("failed", "no_eligible_block", None, 0, 0),
    }


def test_more_epochs_narrow_the_interval() -> None:
    """Shorten the interval with every group of epochs that varies like the ones before."""
    widths = [
        float(primary(spread("0.1", "0.05", epochs))["components"]["constant"]["width"])
        for epochs in (2, 4, 8, 16, 32, 64)
    ]
    assert all(wide > narrow for wide, narrow in pairwise(widths))
