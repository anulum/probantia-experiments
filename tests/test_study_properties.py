# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — properties of a study with a frozen plan
"""Hold a study to properties over generated plans and results.

A plan has up to six epochs with up to three blocks each. The results follow it: an epoch may be
missing from a cohort that says so, and every planned block of a listed epoch has values or a reason.
What the study says about the blocks is counted here without the package and held against the score.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from hypothesis import assume, given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir
from probantia_admission.adapter import Bundle, bundle_at

from improvement_documents import ALTERNATIVES, ARMS, changed, cohort, eligible, encode, excluded
from probantia_experiments.improvement import score
from probantia_experiments.study import ImprovementStudy, scorer_sha256
from study_documents import EXCLUSIONS, plan

# Hypothesis keeps its character tables in a directory: the ignored tool cache, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None, max_examples=60)
VALUES = st.sampled_from([0, 0, 2, -2]) | st.integers(-9000, 9000)


@st.composite
def _plans(draw: st.DrawFn) -> Any:
    """Draw a plan that can reach the support that its own rule asks for."""
    sizes = draw(st.lists(st.integers(1, 3), min_size=2, max_size=6))
    needed = draw(st.integers(1, sorted(sizes)[-2]))
    large = sum(size >= needed for size in sizes)
    planned = {
        f"epoch-{at}": [f"block-{one}" for one in range(size)]
        for at, size in enumerate(sizes, start=1)
    }
    return plan(
        scorer_sha256(),
        planned,
        minimum_eligible_blocks=needed,
        minimum_epochs=draw(st.integers(2, large)),
    )


@st.composite
def _results(draw: st.DrawFn, planned: Any) -> Any:
    """Draw results that follow a plan."""
    epochs = []
    for epoch in planned["epochs"]:
        if draw(st.integers(0, 9)) == 0:
            continue
        blocks: list[Any] = []
        for name in epoch["block_ids"]:
            if draw(st.integers(0, 3)) == 0:
                blocks.append(excluded(name, draw(st.sampled_from([*EXCLUSIONS]))))
                continue
            block = eligible(name, "0", "0")
            for alternative in ALTERNATIVES:
                for arm in ARMS:
                    block["improvements"][alternative][arm] = str(Decimal(draw(VALUES)).scaleb(-5))
            blocks.append(block)
        epochs.append({"epoch_id": epoch["epoch_id"], "blocks": blocks})
    complete = len(epochs) == len(planned["epochs"])
    return changed(cohort([], complete=complete), {("rule",): planned["rule"], ("epochs",): epochs})


PLANNED_RESULTS = _plans().flatmap(lambda planned: st.tuples(st.just(planned), _results(planned)))
TWO_RESULTS = _plans().flatmap(
    lambda planned: st.tuples(st.just(planned), _results(planned), _results(planned))
)


@contextmanager
def _folders(*documents: Any) -> Iterator[list[Bundle]]:
    """Write each document as the results of a study into a folder of its own."""
    with TemporaryDirectory() as place:
        made = []
        for at, document in enumerate(documents):
            folder = Path(place) / f"{at}"
            folder.mkdir()
            (folder / "cohort.json").write_bytes(encode(document))
            made.append(bundle_at(folder))
        yield made


def _expected(planned: Any, results: Any) -> dict[str, str]:
    """Return the state of every planned block, found without the package."""
    listed = {epoch["epoch_id"]: epoch["blocks"] for epoch in results["epochs"]}
    states = {}
    for epoch in planned["epochs"]:
        blocks = {block["block_id"]: block for block in listed.get(epoch["epoch_id"], [])}
        kept = [name for name, block in blocks.items() if block["excluded_for"] is None]
        large = len(kept) >= planned["rule"]["minimum_eligible_blocks"]
        for name in epoch["block_ids"]:
            if name not in blocks:
                state = "missing"
            elif name in kept:
                state = "scored" if large else "excluded"
            else:
                state = EXCLUSIONS[blocks[name]["excluded_for"]]
            states[f"{epoch['epoch_id']}/{name}"] = state
    return states


@PROFILE
@given(PLANNED_RESULTS)
def test_the_answers_agree_with_the_score(drawn: Any) -> None:
    """Account for every planned block as the score counts it, and give the outcome that it has."""
    planned, document = drawn
    study = ImprovementStudy(encode(planned))
    with _folders(document) as [bundle]:
        inspection, outcome = study.inspect(bundle), study.outcome(bundle)
    primary: Any = score(encode(document))["primary"]
    assert inspection.ground is None and outcome is not None
    states = {unit.unit: unit.state for unit in inspection.units}
    assert states == _expected(planned, document)
    assert [unit.name for unit in study.declaration.units] == [*states]
    assert Counter(states.values())["scored"] == primary["counts"]["blocks_included"]
    assert all((unit.reason is None) == (unit.state == "scored") for unit in inspection.units)
    assert outcome.word == primary["outcome"]
    zero = [
        name
        for epoch in document["epochs"]
        for block in epoch["blocks"]
        if states[name := f"{epoch['epoch_id']}/{block['block_id']}"] == "scored"
        and not any(
            sum(Decimal(value) for value in by_arm.values())
            for by_arm in block["improvements"].values()
        )
    ]
    assert outcome.scored_zero == len(zero)


@PROFILE
@given(PLANNED_RESULTS, st.data())
def test_no_block_disappears_or_joins_in_silence(drawn: Any, data: st.DataObject) -> None:
    """Refuse results as soon as one planned block is not listed or one more is."""
    planned, document = drawn
    assume(document["epochs"])
    at = data.draw(st.integers(0, len(document["epochs"]) - 1))
    blocks = document["epochs"][at]["blocks"]
    gone = data.draw(st.integers(0, len(blocks) - 1))
    dropped = [block for place, block in enumerate(blocks) if place != gone]
    joined = [*blocks, eligible("block-9", "0.5", "0.5")]
    study = ImprovementStudy(encode(planned))
    one, two = (changed(document, {("epochs", at, "blocks"): new}) for new in (dropped, joined))
    with _folders(one, two) as bundles:
        assert [study.inspect(bundle).ground for bundle in bundles] == [
            "unaccounted_unit",
            "unplanned_unit",
        ]
        assert [study.outcome(bundle) for bundle in bundles] == [None, None]


@PROFILE
@given(TWO_RESULTS)
def test_a_comparison_depends_on_no_order(drawn: Any) -> None:
    """Find that results agree with themselves, and the same answer for two results either way."""
    planned, one, two = drawn
    study = ImprovementStudy(encode(planned))
    with _folders(one, two) as [first, second]:
        itself = study.compare(first, first)
        there, back = study.compare(first, second), study.compare(second, first)
        units = [study.inspect(bundle).units for bundle in (first, second)]
    assert (itself.result, itself.deciding, itself.reported) == ("agrees", (), ())
    assert there.result == back.result
    assert sorted(line.split(": ")[0] for line in there.deciding + there.reported) == sorted(
        line.split(": ")[0] for line in back.deciding + back.reported
    )
    scores: list[Any] = [score(encode(document)) for document in (one, two)]
    words = [found["primary"]["outcome"] for found in scores]
    assert there.result == "differs" or (units[0] == units[1] and words[0] == words[1])
