# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — a study asked through the interface
"""Ask a study with a frozen plan about real folders: what holds, what is refused and what agrees."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
from probantia_admission.adapter import (
    Bundle,
    Examination,
    PlannedUnit,
    UnitState,
    bundle_at,
    examine_adapter,
)

import probantia_experiments
from improvement_documents import Change, changed, cohort, eligible, encode, excluded
from probantia_experiments.improvement import main as improvement
from probantia_experiments.study import ImprovementStudy, scorer_sha256
from study_documents import DEPARTURES, EARLIER, PLANNED, RESULTS, plan

FAILED, NO_FORECAST, WARMING = "reading_failed", "no_forecast", "warming_up"
NOT_LISTED = "the cohort does not list the epoch"
SMALL_EPOCH = "the epoch has fewer eligible blocks than the rule needs"


def study(**rule: Any) -> ImprovementStudy:
    """Return the synthetic study, under its rule with some changes."""
    return ImprovementStudy(encode(plan(scorer_sha256(), **rule)))


def results(folder: Path, document: Any = RESULTS, **files: bytes) -> Bundle:
    """Write results into a folder of their own, with more files under the names given."""
    folder.mkdir()
    (folder / "cohort.json").write_bytes(encode(document))
    for name, data in files.items():
        (folder / f"{name}.json").write_bytes(data)
    return bundle_at(folder)


def score_of(folder: Path) -> bytes:
    """Return the score of the results in a folder as the command prints it."""
    record = folder.parent / f"{folder.name}.score"
    with record.open("w", encoding="utf-8") as output:
        assert improvement(["score", str(folder / "cohort.json")], output=output) == 0
    return record.read_bytes()


def test_the_declaration_follows_from_the_plan() -> None:
    """Name every planned block with its epoch, and the plan itself as the last freeze."""
    document = encode(plan(scorer_sha256()))
    declared = ImprovementStudy(document).declaration
    assert declared.name == "synthetic-study"
    assert declared.freeze_sha256s == (EARLIER, sha256(document).hexdigest())
    assert declared.scorer_sha256 == scorer_sha256()
    assert declared.units == tuple(
        PlannedUnit(f"{epoch}/{block}", epoch)
        for epoch, blocks in PLANNED.items()
        for block in blocks
    )
    assert declared.outcome_words == (
        "incomplete_enrolment",
        "insufficient_support",
        "practically_established",
        "insufficient_precision",
        "detected_below_margin",
        "not_detected",
    )
    assert declared.decided_by == "experiment"


def test_every_planned_block_is_accounted_for(tmp_path: Path) -> None:
    """Say what became of each block, and count the one that improves on nothing."""
    bundle = results(tmp_path / "first")
    inspection, outcome = study().inspect(bundle), study().outcome(bundle)
    assert inspection.ground is None
    assert inspection.units == (
        UnitState("epoch-1/block-1", "excluded", WARMING),
        UnitState("epoch-1/block-2", "scored", None),
        UnitState("epoch-1/block-3", "scored", None),
        UnitState("epoch-2/block-1", "scored", None),
        UnitState("epoch-2/block-2", "abstained", NO_FORECAST),
        UnitState("epoch-2/block-3", "scored", None),
        UnitState("epoch-3/block-1", "scored", None),
        UnitState("epoch-3/block-2", "scored", None),
        UnitState("epoch-3/block-3", "scored", None),
        UnitState("epoch-4/block-1", "missing", FAILED),
        UnitState("epoch-4/block-2", "excluded", SMALL_EPOCH),
    )
    assert outcome is not None
    assert (outcome.word, outcome.scored_zero, outcome.decided_by) == (
        "practically_established",
        1,
        "experiment",
    )


@pytest.mark.parametrize(
    ("apart", "zero"),
    [
        ({}, 2),
        ({"trend": "0.001"}, 1),
        ({"last_value": "-0.001"}, 1),
    ],
)
def test_a_block_is_zero_when_no_alternative_differs(
    tmp_path: Path, apart: Mapping[str, str], zero: int
) -> None:
    """Count a block whose arms cancel, and none that is better or worse than one alternative."""
    changes: Change = {("epochs", 0, "blocks", 1): eligible("block-2", "0.1", "-0.1", apart=apart)}
    outcome = study().outcome(results(tmp_path / "one", changed(RESULTS, changes)))
    assert outcome is not None
    assert outcome.scored_zero == zero


def test_a_zero_block_of_an_epoch_that_does_not_count_is_not_counted(tmp_path: Path) -> None:
    """Leave the only eligible block of a small epoch out, since it is not scored."""
    changes: Change = {("epochs", 3, "blocks", 1): eligible("block-2", "0", "0")}
    outcome = study().outcome(results(tmp_path / "one", changed(RESULTS, changes)))
    assert outcome is not None
    assert outcome.scored_zero == 1


def test_an_epoch_may_be_missing_from_an_incomplete_cohort(tmp_path: Path) -> None:
    """Accept what says that it is not complete, and name the blocks of the epoch as missing."""
    document = changed(RESULTS, {("enrolment_complete",): False, ("epochs", 1): ...})
    bundle = results(tmp_path / "one", document)
    states = {unit.unit: unit for unit in study().inspect(bundle).units}
    assert [states[f"epoch-2/block-{at}"] for at in (1, 2, 3)] == [
        UnitState(f"epoch-2/block-{at}", "missing", NOT_LISTED) for at in (1, 2, 3)
    ]
    assert len(states) == 11
    outcome = study().outcome(bundle)
    assert outcome is not None
    assert outcome.word == "incomplete_enrolment"


def measured(*values: str, **rule: Any) -> Any:
    """Return the complete results of the plan with one value for all blocks of each epoch."""
    epochs = [
        [eligible(block, value, value) for block in blocks]
        for value, blocks in zip(values, PLANNED.values(), strict=True)
    ]
    return cohort(epochs, minimum_eligible_blocks=2, **rule)


#: Values by epoch and changes of the rule, with the outcome that they have.
OUTCOMES: list[tuple[tuple[str, str, str, str], dict[str, Any], str]] = [
    (("0.10", "0.12", "0.14", "0.12"), {}, "practically_established"),
    (("0.10", "0.12", "0.14", "0.12"), {"maximum_width": "0.01"}, "practically_established"),
    (
        ("0.10", "0.12", "0.14", "0.12"),
        {"margin": "0.2", "maximum_width": "0.01"},
        "insufficient_precision",
    ),
    (("0.10", "0.12", "0.14", "0.12"), {"margin": "0.2"}, "detected_below_margin"),
    (("0.02", "-0.02", "0.01", "-0.01"), {}, "not_detected"),
]


@pytest.mark.parametrize(("values", "rule", "word"), OUTCOMES)
def test_the_outcome_is_that_of_the_score(
    tmp_path: Path, values: tuple[str, str, str, str], rule: dict[str, Any], word: str
) -> None:
    """Return the outcome of the score under the rule of the plan."""
    outcome = study(**rule).outcome(results(tmp_path / "one", measured(*values, **rule)))
    assert outcome is not None
    assert outcome.word == word


def test_too_little_support_is_an_outcome_and_no_refusal(tmp_path: Path) -> None:
    """Accept complete results of which too much was left out."""
    lost: Change = {("epochs", at, "blocks", 1): excluded("block-2", FAILED) for at in (0, 1)}
    outcome = study().outcome(results(tmp_path / "one", changed(RESULTS, lost)))
    assert outcome is not None
    assert outcome.word == "insufficient_support"


def test_the_grounds_are_tried_in_their_order() -> None:
    """Hold the documents of the tests against the declared order."""
    grounds = study().declaration.refusal_grounds
    assert grounds == ("cohort_missing", "unknown_file", *DEPARTURES, "another_score")


@pytest.mark.parametrize(
    ("ground", "change"),
    [(ground, change) for ground, changes in DEPARTURES.items() for change in changes],
    ids=str,
)
def test_a_departure_from_the_plan_is_refused(tmp_path: Path, ground: str, change: Change) -> None:
    """Refuse results that depart from the plan, with no word about units or an outcome."""
    bundle = results(tmp_path / "one", changed(RESULTS, change))
    inspection = study().inspect(bundle)
    assert (inspection.ground, inspection.units) == (ground, ())
    assert study().outcome(bundle) is None


def test_an_unplanned_epoch_is_refused_although_it_has_no_block(tmp_path: Path) -> None:
    """Name the epoch that nobody planned, and not the order in which the epochs stand."""
    empty = {**RESULTS, "epochs": [*RESULTS["epochs"], {"epoch_id": "epoch-9", "blocks": []}]}
    assert study().inspect(results(tmp_path / "results", empty)).ground == "unplanned_unit"


@pytest.mark.parametrize(("first", "second"), [*combinations(DEPARTURES, 2)])
def test_of_two_grounds_the_first_is_named(tmp_path: Path, first: str, second: str) -> None:
    """Name the earlier ground when two apply."""
    both = {**DEPARTURES[first][0], **DEPARTURES[second][0]}
    assert study().inspect(results(tmp_path / "one", changed(RESULTS, both))).ground == first


def test_a_folder_holds_the_cohort_and_no_unknown_file(tmp_path: Path) -> None:
    """Refuse a folder without the cohort before one with a file that means nothing here."""
    (tmp_path / "empty").mkdir()
    (tmp_path / "other").mkdir()
    (tmp_path / "other/notes.txt").write_text("Dropped the third day.", encoding="utf-8")
    for name in ("empty", "other"):
        assert study().inspect(bundle_at(tmp_path / name)).ground == "cohort_missing"
    changed_schema = changed(RESULTS, DEPARTURES["cohort_refused"][0])
    for at, document in enumerate((RESULTS, changed_schema)):
        assert study().inspect(results(tmp_path / f"{at}", document, notes=b"{}")).ground == (
            "unknown_file"
        )
    inner = tmp_path / "inner"
    results(inner)
    (inner / "raw").mkdir()
    (inner / "raw/cohort.json").write_bytes(encode(RESULTS))
    assert study().inspect(bundle_at(inner)).ground == "unknown_file"


def test_a_recorded_score_has_to_be_the_score(tmp_path: Path) -> None:
    """Accept the score that the command printed and refuse every other file in its place."""
    record = score_of(results(tmp_path / "bare").folder)
    held = results(tmp_path / "held", score=record)
    assert study().inspect(held) == study().inspect(bundle_at(tmp_path / "bare"))
    altered = record.replace(b'"practically_established"', b'"not_detected"')
    others = {"altered": altered, "empty": b"", "other": b"{}", "twice": b'{"a": 1, "a": 1}'}
    for name, data in others.items():
        assert data != record
        bundle = results(tmp_path / name, score=data)
        assert study().inspect(bundle).ground == "another_score", name
        assert study().outcome(bundle) is None
    departed = changed(RESULTS, DEPARTURES["unknown_exclusion"][0])
    assert study().inspect(results(tmp_path / "both", departed, score=b"")).ground == (
        "unknown_exclusion"
    )


@pytest.mark.parametrize(
    ("name", "ground"), [("cohort", "cohort_refused"), ("score", "another_score")]
)
def test_a_file_with_a_second_name_is_refused(tmp_path: Path, name: str, ground: str) -> None:
    """Refuse a file that could change through another name while it is judged."""
    bundle = results(tmp_path / "one")
    held = results(tmp_path / "held", score=score_of(bundle.folder))
    os.link(held.folder / f"{name}.json", tmp_path / "second")
    assert study().inspect(held).ground == ground


def test_the_same_results_agree(tmp_path: Path) -> None:
    """Find nothing that differs in another layout of the same document, with or without a score."""
    first = results(tmp_path / "first")
    second = results(
        tmp_path / "second", dict(reversed(RESULTS.items())), score=score_of(first.folder)
    )
    comparison = study().compare(first, second)
    assert (comparison.result, comparison.deciding, comparison.reported) == ("agrees", (), ())


def test_other_numbers_with_the_same_decisions_agree(tmp_path: Path) -> None:
    """Report the numbers that differ, each with both values, and let them decide nothing."""
    value = ("epochs", 0, "blocks", 1, "improvements", "constant", "short")
    first, second = (
        results(tmp_path / "1"),
        results(tmp_path / "2", changed(RESULTS, {value: "0.11"})),
    )
    comparison = study().compare(first, second)
    assert (comparison.result, comparison.deciding) == ("agrees", ())
    places = [line.split(": ")[0] for line in comparison.reported]
    assert places[:4] == [
        f"primary.components.constant.{name}" for name in ("mean", "sd", "lower_bound", "width")
    ]
    assert all(place.startswith("secondary.") for place in places[4:]) and len(places) > 4
    assert len(set(places)) == len(places)
    assert not any("sha256" in place or "display" in place for place in places)
    back = study().compare(second, first)
    for there, return_way in zip(comparison.reported, back.reported, strict=True):
        place, values = there.split(": ")
        assert return_way == f"{place}: {' and '.join(reversed(values.split(' and ')))}"
    assert comparison.reported[0] == (
        'primary.components.constant.mean: "0.11611111111111111" and "0.11694444444444445"'
    )


def test_another_state_or_reason_of_a_block_differs(tmp_path: Path) -> None:
    """Differ when a block was left out for another reason, although no number moves."""
    reason = ("epochs", 0, "blocks", 0, "excluded_for")
    first = results(tmp_path / "1")
    second = results(tmp_path / "2", changed(RESULTS, {reason: NO_FORECAST}))
    comparison = study().compare(first, second)
    assert (comparison.result, comparison.reported) == ("differs", ())
    assert comparison.deciding == (
        "epoch-1/block-1: excluded (warming_up) and abstained (no_forecast)",
    )
    scored: Change = {("epochs", 0, "blocks", 0): eligible("block-1", "0.11", "0.12")}
    comparison = study().compare(first, results(tmp_path / "3", changed(RESULTS, scored)))
    assert comparison.result == "differs"
    assert comparison.deciding == ("epoch-1/block-1: excluded (warming_up) and scored",)
    assert comparison.reported


def test_another_decision_differs(tmp_path: Path) -> None:
    """Name the outcome, the conditions and the relations that are not the same."""
    one = results(tmp_path / "1", measured("0.10", "0.12", "0.14", "0.12"))
    two = results(tmp_path / "2", measured("0.02", "-0.02", "0.01", "-0.01"))
    comparison = study().compare(one, two)
    assert comparison.result == "differs"
    assert set(comparison.deciding) == {
        'primary.outcome: "practically_established" and "not_detected"',
        "primary.conditions.every_lower_bound_above_margin: true and false",
        "primary.conditions.every_lower_bound_above_zero: true and false",
        *(
            f'primary.components.{name}.relations.lower_bound_to_{threshold}: "above" and "below"'
            for name in ("constant", "trend", "last_value")
            for threshold in ("margin", "zero")
        ),
    }


def test_without_a_spread_there_is_nothing_to_compare_with(tmp_path: Path) -> None:
    """Name the numbers that only one of the two has."""
    lost: Change = {
        ("epochs", epoch, "blocks", block): excluded(f"block-{block + 1}", FAILED)
        for epoch, block in ((0, 1), (1, 0))
    }
    whole, less = results(tmp_path / "1"), results(tmp_path / "2", changed(RESULTS, lost))
    comparison = study().compare(whole, less)
    relation = "primary.components.trend.relations.width_to_maximum"
    assert f'{relation}: "below" and nothing' in comparison.deciding
    assert any(
        line.startswith("primary.components.trend.mean: ") and line.endswith(" and nothing")
        for line in comparison.reported
    )
    back = study().compare(less, whole)
    assert f'{relation}: nothing and "below"' in back.deciding
    assert len(back.deciding) == len(comparison.deciding)
    assert len(back.reported) == len(comparison.reported)


def test_refused_results_cannot_be_compared(tmp_path: Path) -> None:
    """Leave the question open and say which results are refused, and why."""
    good = results(tmp_path / "good")
    bad = results(tmp_path / "bad", changed(RESULTS, DEPARTURES["another_rule"][0]))
    worse = results(tmp_path / "worse", changed(RESULTS, DEPARTURES["unplanned_unit"][0]))
    first = "the first results are refused: another_rule"
    second = "the second results are refused: another_rule"
    for one, two, deciding in (
        (bad, good, (first,)),
        (good, bad, (second,)),
        (bad, worse, (first, "the second results are refused: unplanned_unit")),
        (bad, bad, (first, second)),
    ):
        comparison = study().compare(one, two)
        assert (comparison.result, comparison.deciding, comparison.reported) == (
            "undecided",
            deciding,
            (),
        )


def test_the_check_of_the_interface_finds_no_fault(tmp_path: Path) -> None:
    """Answer twice alike about sound and refused results, and leave the files as they are."""
    first = results(tmp_path / "sound").folder
    folders = [
        first,
        results(tmp_path / "scored", score=score_of(first)).folder,
        results(tmp_path / "other", measured("0.1", "0.2", "0.1", "0.3")).folder,
    ]
    for ground, changes in DEPARTURES.items():
        folders.append(results(tmp_path / ground, changed(RESULTS, changes[0])).folder)
    examined = examine_adapter(study, folders)
    assert isinstance(examined, Examination)
    grounds = [bundle.inspection.ground for bundle in examined.bundles]
    assert grounds == [None, None, None, *DEPARTURES]
    assert [[one.result for one in row[:4]] for row in examined.comparisons[:4]] == [
        ["agrees", "agrees", "differs", "undecided"],
        ["agrees", "agrees", "differs", "undecided"],
        ["differs", "differs", "agrees", "undecided"],
        ["undecided"] * 4,
    ]


SCORER = "from probantia_experiments.study import scorer_sha256; print(scorer_sha256())"


def _scorer_of(package: Path) -> str:
    """Return the digest that the scorer states of itself in an interpreter of its own."""
    paths = [str(package.parent), *(path for path in sys.path if path)]
    finished = subprocess.run(
        [sys.executable, "-B", "-P", "-c", SCORER],
        env={"PATH": os.environ["PATH"], "PYTHONPATH": os.pathsep.join(paths)},
        capture_output=True,
        check=True,
        text=True,
    )
    return finished.stdout.strip()


def test_every_source_file_is_part_of_the_scorer(tmp_path: Path) -> None:
    """Get another digest when any source file changes, goes or comes, and from nothing else."""
    package = tmp_path / "probantia_experiments"
    shutil.copytree(Path(probantia_experiments.__file__).parent, package)
    assert _scorer_of(package) == scorer_sha256()
    (package / "notes.txt").write_text("No part of the scorer.", encoding="utf-8")
    assert _scorer_of(package) == scorer_sha256()
    found = {scorer_sha256()}
    quantile = package / "_student_t.py"
    quantile.write_text(quantile.read_text(encoding="utf-8") + "# further\n", encoding="utf-8")
    found.add(_scorer_of(package))
    launch = package / "common/launch.py"
    launch.write_text(launch.read_text(encoding="utf-8") + "# further\n", encoding="utf-8")
    found.add(_scorer_of(package))
    launch.rename(package / "common/launched.py")
    found.add(_scorer_of(package))
    (package / "further.py").touch()
    found.add(_scorer_of(package))
    (package / "further.py").rename(package / "common/further.py")
    found.add(_scorer_of(package))
    assert len(found) == 6
