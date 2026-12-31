# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — trajectories of a simulator with events
"""Read a trajectory, say where it breaks the rules of its plan, and compare two of them exactly.

A file holds one packet for each step: every channel as an IEEE 754 binary64 number and then the
event as one byte, 0 or 1, all little-endian, without a header and without padding. A binary64
number is a fraction, so sums of squares are computed without rounding, and a value that lies on a
limit has the same answer on every machine.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from fractions import Fraction

from probantia_experiments._boundary_plan import BoundaryPlan

type State = tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Trajectory:
    """The state after every recorded step, and the steps at which an event came."""

    states: tuple[State, ...]
    events: tuple[int, ...]


def packet_bytes(plan: BoundaryPlan) -> int:
    """Return the length of one packet of a plan."""
    return struct.calcsize(f"<{len(plan.channels)}dB")


def read_trajectory(data: bytes, plan: BoundaryPlan) -> Trajectory | None:
    """Return the trajectory of a file, or ``None`` when its bytes are no whole packets."""
    size = packet_bytes(plan)
    if len(data) % size or len(data) > plan.steps * size:
        return None
    packets = list(struct.iter_unpack(f"<{len(plan.channels)}dB", data))
    if any(packet[-1] > 1 for packet in packets):
        return None
    return Trajectory(
        states=tuple(packet[:-1] for packet in packets),
        events=tuple(step for step, packet in enumerate(packets) if packet[-1]),
    )


def first_fault(found: Trajectory, plan: BoundaryPlan) -> int | None:
    """Return the first step whose packet breaks a rule: a number that is none, or a wrong event."""
    rule, events = plan.event, set(found.events)
    for step, state in enumerate(found.states):
        level = state[rule.channel]
        sound = level == rule.reset if step in events else level < rule.peak
        if not sound or not all(map(math.isfinite, state)):
            return step
    return None


def mean_squares(one: Trajectory, other: Trajectory) -> tuple[Fraction, ...]:
    """Return for each channel the exact mean of the squared differences of two trajectories."""
    pairs = zip(zip(*one.states, strict=True), zip(*other.states, strict=True), strict=True)
    return tuple(
        sum((Fraction(a) - Fraction(b)) ** 2 for a, b in zip(first, second, strict=True))
        / Fraction(len(first))
        for first, second in pairs
    )


def greatest_distances(one: Trajectory, other: Trajectory) -> tuple[Fraction, ...]:
    """Return for each channel the greatest distance between two trajectories at one step."""
    pairs = zip(zip(*one.states, strict=True), zip(*other.states, strict=True), strict=True)
    return tuple(
        max(abs(Fraction(a) - Fraction(b)) for a, b in zip(first, second, strict=True))
        for first, second in pairs
    )


def shifts(one: Trajectory, other: Trajectory) -> tuple[int, ...] | None:
    """Return how many steps lie between the events of two trajectories, paired in their order.

    The answer is ``None`` when one of them has more events than the other.
    """
    if len(one.events) != len(other.events):
        return None
    return tuple(abs(a - b) for a, b in zip(one.events, other.events, strict=True))


def replay_differences(one: Trajectory, other: Trajectory, plan: BoundaryPlan) -> tuple[int, int]:
    """Count the numbers of two replays that differ, and those that differ beyond the tolerance.

    Two numbers agree when their distance is at most the absolute tolerance of the channel plus the
    relative one of the plan times the greater amount of the two. What is no finite number agrees
    only with itself.
    """
    differing = beyond = 0
    for first, second in zip(one.states, other.states, strict=True):
        for channel, a, b in zip(plan.channels, first, second, strict=True):
            if a == b or (math.isnan(a) and math.isnan(b)):
                continue
            differing += 1
            if not (math.isfinite(a) and math.isfinite(b)):
                beyond += 1
                continue
            left, right = Fraction(a), Fraction(b)
            allowed = channel.replay_atol + plan.replay_rtol * max(abs(left), abs(right))
            beyond += abs(left - right) > allowed
    return differing, beyond
