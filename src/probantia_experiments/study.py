# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — a study that the score of a paired improvement decides
"""Hold the results of a study against the plan that was frozen before it, and let the score decide.

The score of :mod:`probantia_experiments.improvement` takes three things as stated: that the rule
was fixed before the values were known, that every enrolled epoch is listed, and why a block was
left out. A frozen plan holds all three. :class:`ImprovementStudy` compares them with the plan and
refuses results that depart from it, on the first of a closed list of grounds. Results that hold are
answered for through the interface of :mod:`probantia_admission.adapter`, so whoever asks needs to
know nothing about the study.

The results of a study are a folder with ``cohort.json``, the document that the score reads, and
where somebody has already scored it also ``score.json``, what
``probantia-experiments improvement score`` printed.

The command prints the same answers:

.. code-block:: text

    probantia-experiments study scorer
    probantia-experiments study declare PLAN
    probantia-experiments study ask PLAN FOLDER
    probantia-experiments study compare PLAN FIRST SECOND

A package that holds a frozen plan offers its study to others by naming a function without arguments
in the entry point group ``probantia.experiments``; the function returns the study.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterator, Sequence
from hashlib import sha256
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import TextIO

from probantia_admission.adapter import (
    Bundle,
    Comparison,
    Declaration,
    Inspection,
    Outcome,
    PlannedUnit,
    UnitState,
    answer_bytes,
    bundle_at,
)
from probantia_admission.payload import RecordError

from probantia_experiments._cohort_form import Cohort, Epoch, read_cohort
from probantia_experiments._command_report import (
    FileFault,
    emit,
    fault,
    invalid_invocation,
    named_file,
    report,
)
from probantia_experiments._document_files import parse_document, read_document_file
from probantia_experiments._primary_result import (
    PRECEDENCE,
    included_epochs,
    mean,
    primary_result,
)
from probantia_experiments._secondary_estimates import secondary_estimates
from probantia_experiments._strict_json import JsonValue, canonical_sha256
from probantia_experiments._study_plan import Plan, read_plan
from probantia_experiments.improvement import differences
from probantia_experiments.refusal import DocumentError

__all__ = ["ImprovementStudy", "main", "scorer_sha256"]

COHORT_FILE = "cohort.json"
SCORE_FILE = "score.json"

#: Every ground on which a study refuses results. The first that applies is the one it names.
_REFUSAL_GROUNDS = (
    "cohort_missing",
    "unknown_file",
    "cohort_refused",
    "another_registration",
    "another_rule",
    "unplanned_unit",
    "unaccounted_unit",
    "another_order",
    "misstated_enrolment",
    "unknown_exclusion",
    "another_score",
)

_NOT_LISTED = "the cohort does not list the epoch"
_SMALL_EPOCH = "the epoch has fewer eligible blocks than the rule needs"
#: What has to be the same in two scores for the results to agree, and what is only reported.
_DECIDING = re.compile(r"primary\.(?:outcome|conditions\.\w+|components\.\w+\.relations\.\w+)")
_REPORTED = re.compile(r"primary\.components\.\w+\.(?:mean|sd|lower_bound|width)|secondary\..+")
_USAGE = (
    "usage: probantia-experiments study scorer\n"
    "       probantia-experiments study declare PLAN\n"
    "       probantia-experiments study ask PLAN FOLDER\n"
    "       probantia-experiments study compare PLAN FIRST SECOND\n"
    "scorer   print the digest of the installed scorer, which a plan has to name\n"
    "declare  check a plan and print what the study says about itself\n"
    "ask      say whether results hold against the plan, and which outcome they have\n"
    "compare  say whether second results agree with the first\n"
    "Exit 0 stated, declared, accepted or agreeing, 2 a refused plan or no folder of files,\n"
    "3 unavailable file, 4 invalid invocation, 5 refused results, differing or undecided.\n"
)


def _sources(folder: Traversable | Path, place: str = "") -> Iterator[tuple[str, JsonValue]]:
    for entry in folder.iterdir():
        if entry.is_dir():
            yield from _sources(entry, f"{place}{entry.name}/")
        elif entry.name.endswith(".py"):
            yield f"{place}{entry.name}", sha256(entry.read_bytes()).hexdigest()


def scorer_sha256() -> str:
    """Return the digest of the installed scorer, which is this whole package.

    It is the SHA-256 of the canonical JSON object that gives every Python source file of the
    package by its path and the SHA-256 of its bytes. So nobody has to judge which file has a part
    in a result, and a plan is bound to one release.

    Returns
    -------
    str
        The digest in lowercase hexadecimal.

    Examples
    --------
    >>> len(scorer_sha256())
    64
    """
    return canonical_sha256(dict(_sources(resources.files("probantia_experiments"))))


def _departure(plan: Plan, cohort: Cohort) -> str | None:
    """Return the first ground on which a cohort departs from the plan."""
    planned = {epoch.epoch_id: epoch.block_ids for epoch in plan.epochs}
    listed = {epoch.epoch_id: epoch.block_ids for epoch in cohort.epochs}
    pairs = [(set(planned.get(name, ())), set(blocks)) for name, blocks in listed.items()]
    in_order = [(name, blocks) for name, blocks in planned.items() if name in listed]
    departures = {
        "another_registration": (cohort.registration_sha256, cohort.planning_sha256)
        != (plan.registration_sha256, plan.planning_sha256),
        "another_rule": cohort.stated_rule != plan.stated_rule,
        "unplanned_unit": not listed.keys() <= planned.keys()
        or any(found - known for known, found in pairs),
        "unaccounted_unit": any(known - found for known, found in pairs),
        "another_order": list(listed.items()) != in_order,
        "misstated_enrolment": cohort.enrolment_complete != (len(listed) == len(planned)),
        "unknown_exclusion": any(
            block.reason not in plan.exclusions
            for epoch in cohort.epochs
            for block in epoch.excluded
        ),
    }
    return next((ground for ground, applies in departures.items() if applies), None)


def _is_its_score(score: Path, cohort: bytes) -> bool:
    try:
        return not differences(read_document_file(score), cohort)
    except DocumentError:
        return False


def _state(plan: Plan, epoch: Epoch | None, block_id: str, unit: str) -> UnitState:
    """Say what became of one planned block of an epoch that the cohort may not list."""
    if epoch is None:
        return UnitState(unit, "missing", _NOT_LISTED)
    for block in epoch.excluded:
        if block.block_id == block_id:
            return UnitState(unit, plan.exclusions[block.reason], block.reason)
    if len(epoch.eligible) < plan.rule.minimum_eligible_blocks:
        return UnitState(unit, "excluded", _SMALL_EPOCH)
    return UnitState(unit, "scored", None)


def _unit(epoch_id: str, block_id: str) -> str:
    """Name a planned block; no name of an epoch or a block holds the stroke between them."""
    return f"{epoch_id}/{block_id}"


def _leaves(value: JsonValue, place: str) -> Iterator[tuple[str, str]]:
    """Return every value below a member of a score as text, with its place."""
    if isinstance(value, dict):
        for name, inner in value.items():
            yield from _leaves(inner, f"{place}.{name}")
    else:
        yield place, json.dumps(value, allow_nan=False)


def _numbers(cohort: Cohort) -> dict[str, str]:
    secondary: dict[str, JsonValue] = {**secondary_estimates(cohort)}
    return {
        **dict(_leaves(primary_result(cohort), "primary")),
        **dict(_leaves(secondary, "secondary")),
    }


def _apart(first: dict[str, str], second: dict[str, str], places: re.Pattern[str]) -> list[str]:
    """Return every place of a kind at which two results differ, with what each of them has."""
    return [
        f"{place}: {first.get(place, 'nothing')} and {second.get(place, 'nothing')}"
        for place in {**first, **second}
        if places.fullmatch(place) and first.get(place) != second.get(place)
    ]


def _said(state: UnitState) -> str:
    return state.state if state.reason is None else f"{state.state} ({state.reason})"


class ImprovementStudy:
    """A study with a frozen plan, asked through the interface of the admission package.

    :class:`~probantia_experiments.refusal.DocumentError` refuses a plan that is not strict JSON or
    departs from its closed form.

    Parameters
    ----------
    plan : bytes
        The document of the plan, strict JSON.

    Raises
    ------
    DocumentError
        ``another_scorer`` when the plan was frozen with another scorer than the installed one.

    Examples
    --------
    >>> ImprovementStudy(b"{}")
    Traceback (most recent call last):
    ...
    probantia_experiments.refusal.DocumentError: missing_field: the plan lacks schema_id
    """

    def __init__(self, plan: bytes) -> None:
        self._plan = read_plan(parse_document(plan))
        if self._plan.scorer_sha256 != scorer_sha256():
            raise DocumentError("another_scorer", "the plan was frozen with another scorer")
        self._sha256 = sha256(plan).hexdigest()

    @property
    def declaration(self) -> Declaration:
        """Return what the study says about itself.

        The units are the planned blocks in their order, each with its epoch as the parent. The last
        freeze is the plan itself, by the digest of its bytes.
        """
        return Declaration(
            name=self._plan.name,
            freeze_sha256s=(*self._plan.earlier_freeze_sha256s, self._sha256),
            units=tuple(
                PlannedUnit(_unit(epoch.epoch_id, block_id), epoch.epoch_id)
                for epoch in self._plan.epochs
                for block_id in epoch.block_ids
            ),
            refusal_grounds=_REFUSAL_GROUNDS,
            outcome_words=PRECEDENCE,
            decided_by="experiment",
            scorer_sha256=self._plan.scorer_sha256,
        )

    def _held(self, bundle: Bundle) -> Cohort | str:
        """Return the cohort of results that hold against the plan, or the ground of the refusal."""
        if COHORT_FILE not in bundle.files:
            return "cohort_missing"
        if not {COHORT_FILE, SCORE_FILE}.issuperset(bundle.files):
            return "unknown_file"
        try:
            document = read_document_file(bundle.folder / COHORT_FILE)
            cohort = read_cohort(parse_document(document))
        except DocumentError:
            return "cohort_refused"
        ground = _departure(self._plan, cohort)
        if ground is not None:
            return ground
        if SCORE_FILE in bundle.files and not _is_its_score(bundle.folder / SCORE_FILE, document):
            return "another_score"
        return cohort

    def _units(self, cohort: Cohort) -> tuple[UnitState, ...]:
        listed = {epoch.epoch_id: epoch for epoch in cohort.epochs}
        return tuple(
            _state(
                self._plan,
                listed.get(epoch.epoch_id),
                block_id,
                _unit(epoch.epoch_id, block_id),
            )
            for epoch in self._plan.epochs
            for block_id in epoch.block_ids
        )

    def inspect(self, bundle: Bundle) -> Inspection:
        """Say whether results hold against the plan, and what became of every planned block.

        Parameters
        ----------
        bundle : Bundle
            The folder of the results with the list of its files.

        Returns
        -------
        Inspection
            The ground of a refusal, or the state of every planned block with the reason for which
            it was not scored.
        """
        held = self._held(bundle)
        if isinstance(held, str):
            return Inspection(ground=held, units=())
        return Inspection(ground=None, units=self._units(held))

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Return the outcome that the score of the results has.

        Parameters
        ----------
        bundle : Bundle
            The folder of the results with the list of its files.

        Returns
        -------
        Outcome | None
            One of the six outcomes of the score, with the number of scored blocks that improve on
            no alternative and are worse than none; ``None`` for refused results.
        """
        held = self._held(bundle)
        if isinstance(held, str):
            return None
        return Outcome(
            word=str(primary_result(held)["outcome"]),
            scored_zero=sum(
                all(mean(values) == 0 for values in block.values.values())
                for epoch in included_epochs(held)
                for block in epoch.eligible
            ),
            decided_by="experiment",
        )

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Say whether second results agree with the first.

        They agree when every planned block has the same state for the same reason, and when the
        outcome, every condition of the rule and every relation of a number to its threshold are the
        same. Other numbers that differ are reported and decide nothing.

        Parameters
        ----------
        first : Bundle
            The folder of the first results with the list of its files.
        second : Bundle
            The folder of the second results with the list of its files.

        Returns
        -------
        Comparison
            ``undecided`` when either is refused, since then nothing can be compared.
        """
        one, two = self._held(first), self._held(second)
        if isinstance(one, str) or isinstance(two, str):
            refused = [
                f"the {which} results are refused: {held}"
                for which, held in (("first", one), ("second", two))
                if isinstance(held, str)
            ]
            return Comparison(result="undecided", deciding=tuple(refused), reported=())
        units = [
            f"{before.unit}: {_said(before)} and {_said(after)}"
            for before, after in zip(self._units(one), self._units(two), strict=True)
            if before != after
        ]
        numbers = _numbers(one), _numbers(two)
        deciding = (*units, *_apart(*numbers, _DECIDING))
        return Comparison(
            result="differs" if deciding else "agrees",
            deciding=deciding,
            reported=tuple(_apart(*numbers, _REPORTED)),
        )


def _document(answer: Declaration | Inspection | Outcome | Comparison | None) -> JsonValue:
    """Return an answer as its document has it."""
    if answer is None:
        return None
    document: JsonValue = json.loads(answer_bytes(answer))
    return document


def _study(plan: str) -> ImprovementStudy:
    with named_file("PLAN"):
        return ImprovementStudy(read_document_file(Path(plan)))


def _bundle(folder: Path) -> Bundle:
    try:
        return bundle_at(folder)
    except RecordError as error:
        raise DocumentError("not_regular_file", error.detail) from None


def _declare(output: TextIO, study: ImprovementStudy) -> int:
    return report(output, {"status": "declared", "declaration": _document(study.declaration)}, 0)


def _ask(output: TextIO, study: ImprovementStudy, folder: Path) -> int:
    with named_file("FOLDER"):
        bundle = _bundle(folder)
        inspection, outcome = study.inspect(bundle), study.outcome(bundle)
    content = {"inspection": _document(inspection), "outcome": _document(outcome)}
    if inspection.ground is None:
        return report(output, {"status": "accepted", **content}, 0)
    return report(output, {"status": "refused", **content}, 5)


def _compare(output: TextIO, study: ImprovementStudy, first: Path, second: Path) -> int:
    with named_file("FIRST"):
        one = _bundle(first)
    with named_file("SECOND"):
        two = _bundle(second)
    with named_file("FIRST or SECOND"):
        comparison = study.compare(one, two)
    content = {"status": comparison.result, "comparison": _document(comparison)}
    return report(output, content, 0 if comparison.result == "agrees" else 5)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the study command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``scorer``, ``declare PLAN``, ``ask PLAN FOLDER`` or ``compare PLAN FIRST SECOND``; the
        process arguments when omitted. ``--help``, alone or after one of the words, prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for a digest, for a plan that holds, for results that hold against it, whatever their
        outcome is, and for results that agree. 5 for refused results and for results that differ
        or cannot be compared. 2 for a refused plan or a folder with more than regular files, 3 for
        a file or folder that cannot be read and 4 for an invalid invocation. A report that cannot
        be written turns a lower code into 3. Help exits zero.

    Examples
    --------
    >>> main(["ask", "plan.json"])
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    4
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"]) or arguments[1:] in (["--help"], ["-h"]):
        return emit(stream, _USAGE, 0)
    if arguments == ["scorer"]:
        return report(stream, {"status": "stated", "scorer_sha256": scorer_sha256()}, 0)
    try:
        match arguments:
            case ["declare", plan]:
                return _declare(stream, _study(plan))
            case ["ask", plan, folder]:
                return _ask(stream, _study(plan), Path(folder))
            case ["compare", plan, first, second]:
                return _compare(stream, _study(plan), Path(first), Path(second))
            case _:
                return invalid_invocation(stream)
    except FileFault as stopped:
        return fault(stream, stopped)
