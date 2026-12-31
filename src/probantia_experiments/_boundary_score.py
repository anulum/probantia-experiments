# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — score of a predicted validity boundary
"""Decide for every point whether the model reproduced it, and whether that was predicted.

Three answers are kept apart. The boundary is supported only when every point was observed and had
the predicted result. The label of the inside says whether the model works where it should. The
label of the outside says whether it fails where it should, and has a meaning only when it works
somewhere: a model that fails everywhere has no boundary.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from probantia_experiments._boundary_attempts import Results
from probantia_experiments._boundary_plan import BoundaryPlan, Point, Region, Result
from probantia_experiments._trajectory import (
    Trajectory,
    greatest_distances,
    mean_squares,
    shifts,
)

type Answer = Literal["supported", "not_supported", "undecided"]
type OutsideAnswer = Answer | Literal["not_evaluable"]
type Row = tuple[Region, Result, Result | None]

ANSWERS: tuple[Answer, ...] = ("supported", "not_supported", "undecided")
_MODEL_FAILED = "the attempt of the model failed"
_NO_REFERENCE = "the reference was not acquired"
_NO_ROLLOUT = "the rollout was not acquired"
_SHORT_ROLLOUT = "the rollout ends early and shows no failure"


@dataclass(frozen=True, slots=True)
class ChannelError:
    """How far the model is from the simulator in one channel, each rounded to binary64."""

    root_mean_square: float
    greatest: float

    def is_near(self, other: ChannelError, tolerance: Fraction) -> bool:
        """Say whether the root mean square errors of two replays lie within a tolerance."""
        one, two = self.root_mean_square, other.root_mean_square
        if not (math.isfinite(one) and math.isfinite(two)):
            return one == two
        return abs(Fraction(one) - Fraction(two)) <= tolerance


@dataclass(frozen=True, slots=True)
class PointScore:
    """What one point shows.

    ``result`` is None for a point that was not observed. ``errors`` has those of each channel by
    its name and is empty when there is nothing to compare. ``shift`` is the greatest distance of
    two paired events in steps, and None when their numbers differ.
    """

    point: Point
    result: Result | None
    missing: str | None
    failed: tuple[str, ...]
    errors: dict[str, ChannelError]
    shift: int | None

    @property
    def agrees(self) -> bool:
        """Say whether the point had the predicted result."""
        return self.result == self.point.prediction


@dataclass(frozen=True, slots=True)
class BoundaryScore:
    """The three answers of a study with the score of every point."""

    boundary: Answer
    inside: Answer
    outside: OutsideAnswer
    points: tuple[PointScore, ...]


def _rounded(number: Fraction) -> float:
    """Return the nearest binary64 number, which is infinite beyond the greatest one."""
    return float(number) if number <= sys.float_info.max else math.inf


def _root(square: Fraction) -> float:
    """Return the root of an exact number that is not negative, rounded to binary64."""
    under = square.denominator << 64
    return _rounded(Fraction(math.isqrt(square.numerator * square.denominator << 128), under))


def _compared(point: Point, one: Trajectory, other: Trajectory, plan: BoundaryPlan) -> PointScore:
    """Hold a complete rollout against its reference, condition by condition."""
    squares, greatest = mean_squares(one, other), greatest_distances(one, other)
    moved = shifts(one, other)
    failed = [
        f"error of {channel.name}"
        for channel, square in zip(plan.channels, squares, strict=True)
        if square > channel.limit**2
    ]
    if moved is None:
        failed.append("number of events")
    elif any(shift > plan.event.greatest_shift for shift in moved):
        failed.append("time of an event")
    return PointScore(
        point=point,
        result="fail" if failed else "pass",
        missing=None,
        failed=tuple(failed),
        errors={
            channel.name: ChannelError(_root(square), _rounded(distance))
            for channel, square, distance in zip(plan.channels, squares, greatest, strict=True)
        },
        shift=None if moved is None else max(moved, default=0),
    )


def _scored(point: Point, results: Results, plan: BoundaryPlan) -> PointScore:
    reference, rollout = results.references[point.name], results.rollouts[point.name]
    if rollout.state == "failed":
        # A model that fails has failed, whether or not somebody computed the reference.
        return PointScore(point, "fail", None, (_MODEL_FAILED,), {}, None)
    if rollout.state == "incomplete":
        return PointScore(point, None, _SHORT_ROLLOUT, (), {}, None)
    if rollout.trajectory is None or reference.trajectory is None:
        missing = _NO_ROLLOUT if rollout.trajectory is None else _NO_REFERENCE
        return PointScore(point, None, missing, (), {}, None)
    return _compared(point, reference.trajectory, rollout.trajectory, plan)


def _label(results: list[Result | None], wanted: Result) -> Answer:
    """Say whether every point has a result, and the wanted one."""
    if any(result not in (wanted, None) for result in results):
        return "not_supported"
    return "undecided" if None in results else "supported"


def answers(rows: Sequence[Row], required: int) -> tuple[Answer, Answer, OutsideAnswer]:
    """Give the three answers of a study from what its points show.

    Parameters
    ----------
    rows : Sequence[Row]
        The region, the prediction and the result of every point.
    required : int
        How many points inside have to pass before the outside means anything.

    Returns
    -------
    tuple[Answer, Answer, OutsideAnswer]
        The answers for the boundary, for the inside and for the outside.

    Examples
    --------
    >>> answers([("inside", "pass", "pass"), ("outside", "fail", None)], 1)
    ('undecided', 'supported', 'undecided')
    """
    inside: list[Result | None] = [result for region, _, result in rows if region == "inside"]
    outside: list[Result | None] = [result for region, _, result in rows if region == "outside"]
    works = inside.count("pass") >= required
    boundary: Answer = "supported"
    if any(result not in (prediction, None) for _, prediction, result in rows):
        boundary = "not_supported"
    elif not works or any(result is None for _, _, result in rows):
        boundary = "undecided"
    return (
        boundary,
        _label(inside, "pass"),
        _label(outside, "fail") if works else "not_evaluable",
    )


def boundary_score(results: Results, plan: BoundaryPlan) -> BoundaryScore:
    """Score every point and give the three answers of the study.

    Parameters
    ----------
    results : Results
        Results that hold against the plan.
    plan : BoundaryPlan
        The plan of the study.

    Returns
    -------
    BoundaryScore
        One observed disagreement is enough for ``not_supported``, whatever is missing. Without one
        the boundary is ``supported`` when nothing is missing and the outside can be evaluated, and
        ``undecided`` otherwise.
    """
    points = tuple(_scored(point, results, plan) for point in plan.points)
    rows: list[Row] = [(one.point.region, one.point.prediction, one.result) for one in points]
    boundary, inside, outside = answers(rows, plan.required_inside_passes)
    return BoundaryScore(boundary=boundary, inside=inside, outside=outside, points=points)
