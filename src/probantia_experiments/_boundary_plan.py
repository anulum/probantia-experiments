# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — plan of a predicted validity boundary
"""Read the plan of a boundary study: what was fixed before the model was trained.

The plan holds the form of a trajectory, the limits of every number, the rules for an event, and
every held-out point with its region and the result that is predicted for it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Final, Literal

from probantia_experiments._cohort_form import IDENTIFIER
from probantia_experiments._document_form import DIGEST, Members, matching, once
from probantia_experiments._strict_json import JsonValue
from probantia_experiments.refusal import DocumentError

BOUNDARY_PLAN_SCHEMA = "probantia_experiments.boundary_plan.v1"
MAX_CHANNELS = 16
MAX_POINTS = 10_000
#: As many steps as a file of sixteen channels has room for within the bound of a document.
MAX_STEPS = 100_000
MAX_FREEZES = 64

type Region = Literal["inside", "outside"]
type Result = Literal["pass", "fail"]

_SCHEMA = re.compile(re.escape(BOUNDARY_PLAN_SCHEMA))
_REGIONS: Final[dict[str, Region]] = {"inside": "inside", "outside": "outside"}
_RESULTS: Final[tuple[Result, Result]] = ("fail", "pass")
_REGION = re.compile("|".join(_REGIONS))
_RESULT = re.compile("|".join(_RESULTS))
#: A decimal number that is not negative, with an exponent of at most two digits.
_BOUND = re.compile(r"(?:0|[1-9][0-9]{0,17})(?:\.[0-9]{1,18})?(?:e-?[1-9][0-9]?)?")
_SIGNED = re.compile(rf"-?{_BOUND.pattern}")


@dataclass(frozen=True, slots=True)
class Channel:
    """One number of a trajectory at every step.

    ``limit`` bounds the root mean square error of a rollout. ``replay_atol`` is the absolute part
    of the tolerance between two replays.
    """

    name: str
    limit: Fraction
    replay_atol: Fraction


@dataclass(frozen=True, slots=True)
class EventRule:
    """What an event does to one channel.

    After an event the channel has exactly the ``reset`` value; after any other step it is below
    the ``peak``. An event may come ``greatest_shift`` steps earlier or later than in the reference.
    """

    channel: int
    reset: float
    peak: float
    greatest_shift: int


@dataclass(frozen=True, slots=True)
class Point:
    """One held-out point with its region and the result that is predicted for it."""

    name: str
    region: Region
    prediction: Result


@dataclass(frozen=True, slots=True)
class BoundaryPlan:
    """The plan of a boundary study as its document states it."""

    name: str
    earlier_freeze_sha256s: tuple[str, ...]
    scorer_sha256: str
    steps: int
    channels: tuple[Channel, ...]
    event: EventRule
    replay_rtol: Fraction
    points: tuple[Point, ...]
    required_inside_passes: int


def _channel(value: JsonValue, where: str) -> Channel:
    entry = Members(value, where)
    channel = Channel(
        name=entry.matching("name", IDENTIFIER),
        limit=entry.number("limit", _BOUND),
        replay_atol=entry.number("replay_atol", _BOUND),
    )
    entry.close()
    return channel


def _event(value: JsonValue, where: str, channels: tuple[Channel, ...]) -> EventRule:
    entry = Members(value, where)
    name = entry.matching("channel", IDENTIFIER)
    names = [channel.name for channel in channels]
    if name not in names:
        raise DocumentError("invalid_value", f"{where}.channel is no channel of the plan")
    rule = EventRule(
        channel=names.index(name),
        reset=float(entry.matching("reset", _SIGNED)),
        peak=float(entry.matching("peak", _SIGNED)),
        greatest_shift=entry.count("greatest_shift", 0),
    )
    entry.close()
    if rule.reset >= rule.peak:
        raise DocumentError("invalid_value", f"{where}.reset is not below the peak")
    return rule


def _point(value: JsonValue, where: str) -> Point:
    entry = Members(value, where)
    point = Point(
        name=entry.matching("name", IDENTIFIER),
        region=_REGIONS[matching(*entry.take("region"), _REGION)],
        prediction=_RESULTS[matching(*entry.take("prediction"), _RESULT) == "pass"],
    )
    entry.close()
    return point


def read_boundary_plan(value: JsonValue) -> BoundaryPlan:
    """Read the document of a plan and refuse every departure from its form.

    Parameters
    ----------
    value : JsonValue
        The parsed document.

    Returns
    -------
    BoundaryPlan
        The plan with the exact numbers of its limits.

    Raises
    ------
    DocumentError
        For a member that is missing, unknown or of another form, for a name that stands twice,
        and for a plan that no result could support: without a channel, without a point in one of
        the regions, or with more required passes than there are points inside.
    """
    entry = Members(value, "the plan")
    entry.matching("schema_id", _SCHEMA)
    channels = tuple(_channel(*item) for item in entry.array("channels", MAX_CHANNELS))
    once(tuple(channel.name for channel in channels), "the plan.channels")
    points = tuple(_point(*item) for item in entry.array("points", MAX_POINTS))
    once(tuple(point.name for point in points), "the plan.points")
    plan = BoundaryPlan(
        name=entry.matching("name", IDENTIFIER),
        earlier_freeze_sha256s=entry.names("earlier_freeze_sha256s", DIGEST, MAX_FREEZES),
        scorer_sha256=entry.digest("scorer_sha256"),
        steps=entry.count("steps", 1),
        channels=channels,
        event=_event(*entry.take("event"), channels),
        replay_rtol=entry.number("replay_rtol", _BOUND),
        points=points,
        required_inside_passes=entry.count("required_inside_passes", 1),
    )
    entry.close()
    if plan.steps > MAX_STEPS:
        raise DocumentError("invalid_value", f"the plan.steps is above {MAX_STEPS}")
    inside = sum(point.region == "inside" for point in points)
    if not inside < len(points) or plan.required_inside_passes > inside:
        raise DocumentError("invalid_value", "the plan.points cannot show a boundary")
    return plan
