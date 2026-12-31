# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — study of a predicted validity boundary
"""Ask whether a model knows where it holds, against a plan that was frozen before its training.

A learned surrogate of a simulator comes with a report that says for every held-out point whether
the model will reproduce the simulator there. The plan fixes these predictions, the form of a
trajectory and every limit before the first of them exists. :class:`BoundaryStudy` holds results
against it and answers through the interface of :mod:`probantia_admission.adapter`.

A point passes when the model reproduces the number and the times of the events and stays within
the limit of every channel over the whole trajectory. All of this is computed without rounding.

The command prints the same answers, and with ``score`` everything behind them:

.. code-block:: text

    probantia-experiments boundary scorer [FILE]
    probantia-experiments boundary declare PLAN
    probantia-experiments boundary ask PLAN FOLDER
    probantia-experiments boundary score PLAN FOLDER
    probantia-experiments boundary compare PLAN FIRST SECOND
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from hashlib import sha256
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
)

from probantia_experiments._adapter_command import (
    ask,
    compare,
    declare,
    folder_bundle,
    state_scorer,
)
from probantia_experiments._boundary_attempts import (
    REFUSAL_GROUNDS,
    Attempt,
    Results,
    ResultsRefusedError,
    read_results,
)
from probantia_experiments._boundary_plan import BoundaryPlan, read_boundary_plan
from probantia_experiments._boundary_score import (
    ANSWERS,
    BoundaryScore,
    PointScore,
    boundary_score,
)
from probantia_experiments._command_report import (
    FileFault,
    emit,
    fault,
    invalid_invocation,
    named_file,
    report,
)
from probantia_experiments._document_files import parse_document, read_document_file
from probantia_experiments._installed_scorer import installed_sha256
from probantia_experiments._strict_json import JsonValue
from probantia_experiments._trajectory import replay_differences
from probantia_experiments.refusal import DocumentError

__all__ = ["BoundaryStudy", "main"]

SCORE_SCHEMA = "probantia_experiments.boundary_score.v1"

_USAGE = (
    "usage: probantia-experiments boundary scorer [FILE]\n"
    "       probantia-experiments boundary declare PLAN\n"
    "       probantia-experiments boundary ask PLAN FOLDER\n"
    "       probantia-experiments boundary score PLAN FOLDER\n"
    "       probantia-experiments boundary compare PLAN FIRST SECOND\n"
    "scorer   print the digest of the installed scorer, which a plan has to name, and write\n"
    "         the document that has this digest into the new FILE\n"
    "declare  check a plan and print what the study says about itself\n"
    "ask      say whether results hold against the plan, and which outcome they have\n"
    "score    print the three answers, their table and the score of every point\n"
    "compare  say whether the results of a replay agree with the first\n"
    "Exit 0 stated, declared, accepted, scored or agreeing, 2 a refused plan or no folder of\n"
    "files, 3 unavailable file, 4 invalid invocation, 5 refused results, differing or undecided.\n"
)


def _apart(place: str, one: Attempt, other: Attempt, plan: BoundaryPlan) -> tuple[str, str]:
    """Say what differs between two attempts at a point: what decides, and what is reported."""
    if one.state != other.state:
        return f"{place}: {one.state} and {other.state}", ""
    if one.trajectory is None or other.trajectory is None or one.trajectory == other.trajectory:
        return "", ""
    if len(one.trajectory.states) != len(other.trajectory.states):
        return f"{place}: another number of steps", ""
    if one.trajectory.events != other.trajectory.events:
        return f"{place}: other events", ""
    differing, beyond = replay_differences(one.trajectory, other.trajectory, plan)
    if beyond:
        return f"{place}: {beyond} numbers differ beyond the tolerance", ""
    return "", f"{place}: {differing} numbers differ within the tolerance"


def _file(attempt: Attempt) -> JsonValue:
    return {"state": attempt.state, "sha256": attempt.sha256}


def _point(one: PointScore, results: Results) -> JsonValue:
    return {
        "name": one.point.name,
        "region": one.point.region,
        "prediction": one.point.prediction,
        "result": one.result,
        "missing": one.missing,
        "failed": list(one.failed),
        "reference": _file(results.references[one.point.name]),
        "rollout": _file(results.rollouts[one.point.name]),
        "errors": {
            name: {
                "root_mean_square": repr(error.root_mean_square),
                "greatest": repr(error.greatest),
            }
            for name, error in one.errors.items()
        },
        "greatest_shift": one.shift,
    }


def _table(score: BoundaryScore) -> JsonValue:
    """Count the points by region, prediction and result, those without a result included."""
    return {
        region: {
            prediction: {
                word: sum(
                    (one.point.region, one.point.prediction, one.result)
                    == (region, prediction, result)
                    for one in score.points
                )
                for word, result in (("pass", "pass"), ("fail", "fail"), ("unavailable", None))
            }
            for prediction in ("pass", "fail")
        }
        for region in ("inside", "outside")
    }


class BoundaryStudy:
    """A study of a predicted validity boundary, asked through the interface of the admission package.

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
    >>> BoundaryStudy(b"{}")
    Traceback (most recent call last):
    ...
    probantia_experiments.refusal.DocumentError: missing_field: the plan lacks schema_id
    """

    def __init__(self, plan: bytes) -> None:
        self._plan = read_boundary_plan(parse_document(plan))
        if self._plan.scorer_sha256 != installed_sha256():
            raise DocumentError("another_scorer", "the plan was frozen with another scorer")
        self._sha256 = sha256(plan).hexdigest()

    @property
    def declaration(self) -> Declaration:
        """Return what the study says about itself.

        The units are the held-out points in their order, each with its region as the parent. The
        last freeze is the plan itself, by the digest of its bytes.
        """
        return Declaration(
            name=self._plan.name,
            freeze_sha256s=(*self._plan.earlier_freeze_sha256s, self._sha256),
            units=tuple(PlannedUnit(point.name, point.region) for point in self._plan.points),
            refusal_grounds=REFUSAL_GROUNDS,
            outcome_words=ANSWERS,
            decided_by="experiment",
            scorer_sha256=self._plan.scorer_sha256,
        )

    def _held(self, bundle: Bundle) -> Results | str:
        try:
            return read_results(bundle, self._plan)
        except ResultsRefusedError as refused:
            return refused.ground

    def score(self, bundle: Bundle) -> BoundaryScore | str:
        """Return the three answers with the score of every point.

        Parameters
        ----------
        bundle : Bundle
            The folder of the results with the list of its files.

        Returns
        -------
        BoundaryScore | str
            The score, or the ground on which the results are refused.
        """
        held = self._held(bundle)
        return held if isinstance(held, str) else boundary_score(held, self._plan)

    def score_document(self, bundle: Bundle) -> dict[str, JsonValue] | str:
        """Return the score as a document that names every file on which it rests.

        Parameters
        ----------
        bundle : Bundle
            The folder of the results with the list of its files.

        Returns
        -------
        dict[str, JsonValue] | str
            The document, whose form is the schema ``probantia_experiments.boundary_score.v1``, or
            the ground on which the results are refused.
        """
        held = self._held(bundle)
        if isinstance(held, str):
            return held
        found = boundary_score(held, self._plan)
        return {
            "schema_id": SCORE_SCHEMA,
            "status": "scored",
            "plan_sha256": self._sha256,
            "scorer_sha256": self._plan.scorer_sha256,
            "model_sha256": held.model_sha256,
            "report_sha256": held.report_sha256,
            "boundary": found.boundary,
            "inside": found.inside,
            "outside": found.outside,
            "table": _table(found),
            "points": [_point(one, held) for one in found.points],
        }

    def inspect(self, bundle: Bundle) -> Inspection:
        """Say whether results hold against the plan, and what became of every held-out point.

        Parameters
        ----------
        bundle : Bundle
            The folder of the results with the list of its files.

        Returns
        -------
        Inspection
            The ground of a refusal, or the state of every point. A failed attempt of the model is
            an observed failure and has a score.
        """
        found = self.score(bundle)
        if isinstance(found, str):
            return Inspection(ground=found, units=())
        return Inspection(
            ground=None,
            units=tuple(
                UnitState(
                    one.point.name, "scored" if one.missing is None else "missing", one.missing
                )
                for one in found.points
            ),
        )

    def outcome(self, bundle: Bundle) -> Outcome | None:
        """Return whether the predicted boundary is supported.

        Parameters
        ----------
        bundle : Bundle
            The folder of the results with the list of its files.

        Returns
        -------
        Outcome | None
            ``supported``, ``not_supported`` or ``undecided``, with the number of points whose
            result is not the predicted one as those that score zero; ``None`` for refused results.
        """
        found = self.score(bundle)
        if isinstance(found, str):
            return None
        wrong = sum(one.result is not None and not one.agrees for one in found.points)
        return Outcome(word=found.boundary, scored_zero=wrong, decided_by="experiment")

    def compare(self, first: Bundle, second: Bundle) -> Comparison:
        """Say whether the results of a replay agree with the first.

        They agree when the model and its report are the same, every attempt has the same state,
        length and events, every number lies within the tolerance of the plan, and every point has
        the same result and the same errors within the absolute tolerance. Numbers that differ
        within the tolerance are reported and decide nothing.

        Parameters
        ----------
        first : Bundle
            The folder of the first results with the list of its files.
        second : Bundle
            The folder of the replay with the list of its files.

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
        stated = (
            ("another model", one.model_sha256, two.model_sha256),
            ("another report", one.report_sha256, two.report_sha256),
        )
        deciding = [text for text, before, after in stated if before != after]
        found = [
            _apart(f"{kind} {name}", before[name], after[name], self._plan)
            for kind, before, after in (
                ("reference", one.references, two.references),
                ("rollout", one.rollouts, two.rollouts),
            )
            for name in before
        ]
        deciding += [decides for decides, _ in found if decides]
        scores = boundary_score(one, self._plan), boundary_score(two, self._plan)
        for before, after in zip(scores[0].points, scores[1].points, strict=True):
            if before.result != after.result:
                deciding.append(f"{before.point.name}: {before.result} and {after.result}")
            deciding += [
                f"{before.point.name}: the error of {channel.name} differs beyond the tolerance"
                for channel in self._plan.channels
                if channel.name in before.errors and channel.name in after.errors
                if not before.errors[channel.name].is_near(
                    after.errors[channel.name], channel.replay_atol
                )
            ]
        return Comparison(
            result="differs" if deciding else "agrees",
            deciding=tuple(deciding),
            reported=tuple(reported for _, reported in found if reported),
        )


def _study(plan: str) -> BoundaryStudy:
    with named_file("PLAN"):
        return BoundaryStudy(read_document_file(Path(plan)))


def _score(output: TextIO, study: BoundaryStudy, folder: Path) -> int:
    with named_file("FOLDER"):
        found = study.score_document(folder_bundle(folder))
    if isinstance(found, str):
        return report(output, {"status": "refused", "ground": found}, 5)
    return report(output, found, 0)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the boundary command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``scorer [FILE]``, ``declare PLAN``, ``ask PLAN FOLDER``, ``score PLAN FOLDER`` or
        ``compare PLAN FIRST SECOND``; the process arguments when omitted. ``--help``, alone or
        after one of the words, prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for a digest, for a plan that holds, for results that hold against it, whatever their
        outcome is, and for a replay that agrees. 5 for refused results and for a replay that
        differs or cannot be compared. 2 for a refused plan or a folder with more than regular
        files, 3 for a file or folder that cannot be read and 4 for an invalid invocation. A report
        that cannot be written turns a lower code into 3. Help exits zero.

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
    try:
        match arguments:
            case ["scorer"]:
                return state_scorer(stream)
            case ["scorer", file]:
                return state_scorer(stream, file)
            case ["declare", plan]:
                return declare(stream, _study(plan))
            case ["ask", plan, folder]:
                return ask(stream, _study(plan), Path(folder))
            case ["score", plan, folder]:
                return _score(stream, _study(plan), Path(folder))
            case ["compare", plan, first, second]:
                return compare(stream, _study(plan), Path(first), Path(second))
            case _:
                return invalid_invocation(stream)
    except FileFault as stopped:
        return fault(stream, stopped)
