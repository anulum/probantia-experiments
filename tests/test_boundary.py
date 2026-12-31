# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — tests of the study of a predicted boundary
"""Hold every rule of a boundary study at its limit, and its answers against a second statement."""

from __future__ import annotations

import io
import json
import math
import struct
import sys
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir
from probantia_admission.adapter import Bundle, bundle_at, check_adapter

from boundary_documents import (
    RESET,
    STEPS,
    WRONG,
    Packet,
    changed,
    digest,
    lay,
    moved,
    packed,
    plan,
    reference,
)
from probantia_experiments._boundary_plan import read_boundary_plan
from probantia_experiments._boundary_score import BoundaryScore, ChannelError, PointScore
from probantia_experiments._trajectory import (
    Trajectory,
    mean_squares,
    read_trajectory,
    replay_differences,
)
from probantia_experiments.boundary import BoundaryStudy, main
from probantia_experiments.refusal import DocumentError

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None)


NAMES = [one["name"] for one in plan()["points"]]


def study(**changes: Any) -> BoundaryStudy:
    """Return the small study."""
    return BoundaryStudy(json.dumps(plan(**changes)).encode())


def scored(folder: Path, **changes: Any) -> BoundaryScore:
    """Return the score of results that hold."""
    found = study(**changes).score(bundle_at(folder))
    assert isinstance(found, BoundaryScore), found
    return found


def point(score: BoundaryScore, name: str) -> PointScore:
    """Return the score of one point."""
    return next(one for one in score.points if one.point.name == name)


def run(*arguments: object) -> tuple[int, dict[str, Any]]:
    """Return the exit code and the report of the command."""
    output = io.StringIO()
    code = main([str(argument) for argument in arguments], output=output)
    return code, json.loads(output.getvalue())


def test_a_predicted_boundary_is_supported(tmp_path: Path) -> None:
    """Accept results in which the model holds inside and fails outside, as predicted."""
    score = scored(lay(tmp_path / "a", {}))
    assert (score.boundary, score.inside, score.outside) == ("supported",) * 3
    assert [one.result for one in score.points] == ["pass", "pass", "fail", "fail"]
    none = ChannelError(root_mean_square=0.0, greatest=0.0)
    assert point(score, "in-1").errors == {"v": none, "w": none}
    # Six of the eight steps have no event, and there the level is nine too high.
    assert point(score, "out-1").failed == ("error of v",)
    assert point(score, "out-1").errors["v"] == ChannelError(math.sqrt(9 * 9 * 6 / 8), 9.0)


def test_an_error_on_the_limit_passes_and_the_next_number_fails(tmp_path: Path) -> None:
    """Compare without rounding: move every number of w by the limit, and by the next one."""
    for name, by, result in (
        ("on", 0.5, "pass"),
        ("over", math.nextafter(0.5, 1), "fail"),
        ("under", math.nextafter(0.5, 0), "pass"),
    ):
        # The states of w are small whole numbers, so these sums are exact.
        packets = [(v, by, event) for v, _, event in reference()]
        zero = [(v, 0.0, event) for v, _, event in reference()]
        files = {"rollout/in-1": packed(packets), "reference/in-1": packed(zero)}
        found = point(scored(lay(tmp_path / name, files)), "in-1")
        assert (name, found.result) == (name, result)
        assert found.errors["w"] == ChannelError(root_mean_square=by, greatest=by)


def test_an_event_may_come_one_step_earlier_or_later(tmp_path: Path) -> None:
    """Pair the events in their order, and count their steps and not their times."""

    def with_events(*steps: int) -> bytes:
        level = [(-60.0, 0.0, 0)] * STEPS
        made: list[Packet] = [
            (RESET, 0.0, 1) if at in steps else packet for at, packet in enumerate(level)
        ]
        return packed(made)

    wide = [{"name": name, "limit": "1000", "replay_atol": "0"} for name in ("v", "w")]
    for steps, shift, failed in (
        ((2, 6), 0, ()),
        ((1, 7), 1, ()),
        ((2, 4), 2, ("time of an event",)),
        ((4, 6), 2, ("time of an event",)),
        ((2,), None, ("number of events",)),
        ((), None, ("number of events",)),
    ):
        files = {"reference/in-1": with_events(2, 6), "rollout/in-1": with_events(*steps)}
        folder = lay(tmp_path / "-".join(map(str, ("e", *steps))), files)
        found = point(scored(folder, channels=wide), "in-1")
        assert (found.shift, found.failed) == (shift, failed)
    quiet = {"reference/in-1": with_events(), "rollout/in-1": with_events()}
    assert point(scored(lay(tmp_path / "quiet", quiet)), "in-1").shift == 0


def expected(results: tuple[str, ...]) -> tuple[str, str, str]:
    """State the rules of the three answers once more, from the results of the four points."""
    inside, outside = results[:2], results[2:]
    wrong = "fail" in inside or "pass" in outside
    works = inside == ("pass", "pass")
    whole = "missing" not in results
    boundary = "not_supported" if wrong else "supported" if whole and works else "undecided"
    first = (
        "not_supported" if "fail" in inside else "undecided" if "missing" in inside else "supported"
    )
    if not works:
        return boundary, first, "not_evaluable"
    if "pass" in outside:
        return boundary, first, "not_supported"
    return boundary, first, "undecided" if "missing" in outside else "supported"


@pytest.mark.parametrize(
    "results", list(product(("pass", "fail", "missing"), repeat=4)), ids="-".join
)
def test_the_three_answers_follow_from_the_points(results: tuple[str, ...], tmp_path: Path) -> None:
    """Go through every combination of what four points can show."""
    files: dict[str, bytes | None] = {}
    shown = {"pass": packed(reference()), "fail": packed(WRONG), "missing": None}
    for name, result in zip(("in-1", "in-2", "out-1", "out-2"), results, strict=True):
        files[f"rollout/{name}"] = shown[result]
    score = scored(lay(tmp_path / "a", files))
    assert (score.boundary, score.inside, score.outside) == expected(results)


def test_a_failed_attempt_is_a_failure_and_an_absent_file_is_none(tmp_path: Path) -> None:
    """Score a model that broke, and leave open what nobody acquired."""
    broken = packed([*reference()[:3], (math.nan, 0.0, 0)])
    files = {"rollout/out-1": broken, "reference/out-1": None, "rollout/out-2": broken}
    folder = lay(tmp_path / "a", files, **{"out-1": "failed", "out-2": "failed"})
    score = scored(folder)
    assert score.boundary == "supported"
    assert point(score, "out-1").failed == ("the attempt of the model failed",)
    inspection = study().inspect(bundle_at(folder))
    assert {unit.state for unit in inspection.units} == {"scored"}
    for absent, reason in (
        ("reference/in-1", "the reference was not acquired"),
        ("rollout/in-1", "the rollout was not acquired"),
    ):
        unit = study().inspect(bundle_at(lay(tmp_path / absent, {absent: None}))).units[0]
        assert (unit.unit, unit.state, unit.reason) == ("in-1", "missing", reason)
    for end in (0, STEPS - 1):
        short = {"rollout/out-1": packed(reference()[:end])}
        score = scored(lay(tmp_path / f"short-{end}", short, **{"out-1": "incomplete"}))
        assert score.boundary == "undecided"
        assert point(score, "out-1").missing == "the rollout ends early and shows no failure"


def _without(folder: Path) -> None:
    (folder / "attempts.json").unlink()


def _document(**changes: Any) -> Any:
    def change(folder: Path) -> None:
        path = folder / "attempts.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))

    return change


def _in_document(*place: str | int, value: Any) -> Any:
    def change(folder: Path) -> None:
        path = folder / "attempts.json"
        path.write_text(json.dumps(changed(json.loads(path.read_text()), place, value)))

    return change


def _reordered(folder: Path) -> None:
    path = folder / "attempts.json"
    document = json.loads(path.read_text())
    path.write_text(json.dumps({**document, "points": document["points"][::-1]}))


def _replaced(file: str, data: bytes, state: str = "complete") -> Any:
    def change(folder: Path) -> None:
        kind, name = file.split("/")
        lay(folder, {file: data}, **({name: state} if kind == "rollout" else {}))

    return change


SOUND = packed(reference())
REFUSED = {
    "attempts_missing": [_without],
    "attempts_refused": [
        lambda folder: (folder / "attempts.json").write_text("{"),
        _document(more=1),
        _document(schema_id="other"),
        _document(model_sha256="x"),
        _in_document("points", 0, "rollout", "state", value="lost"),
        _in_document("points", 0, "rollout", "sha256", value=None),
        _in_document("points", 0, "rollout", value={"state": "not_acquired", "sha256": "0" * 64}),
        _in_document("points", 0, "reference", "state", value="failed"),
        _in_document("points", 0, "reference", "state", value="incomplete"),
        _in_document("points", 0, "name", value="a/b"),
    ],
    "other_points": [
        _document(points=[]),
        _in_document("points", 0, "name", value="in-2"),
        _reordered,
    ],
    "other_files": [
        lambda folder: (folder / "note.txt").write_text("a"),
        lambda folder: (folder / "rollout/in-1").unlink(),
    ],
    "other_bytes": [lambda folder: (folder / "rollout/in-1").write_bytes(packed(moved(0.1)))],
    "broken_file": [
        _replaced("rollout/in-1", SOUND[:-1]),
        _replaced("rollout/in-1", SOUND + SOUND[:17]),
        _replaced("rollout/in-1", SOUND[:-1] + b"\2"),
    ],
    "broken_reference": [
        _replaced("reference/in-1", SOUND[:-17]),
        _replaced("reference/in-1", packed([(20.0, 0.0, 0)] * STEPS)),
    ],
    "misstated_rollout": [
        _replaced("rollout/in-1", SOUND[:-17]),
        _replaced("rollout/in-1", SOUND, "failed"),
        _replaced("rollout/in-1", SOUND[:-17], "failed"),
        _replaced("rollout/in-1", b"", "failed"),
        _replaced("rollout/in-1", SOUND, "incomplete"),
        _replaced("rollout/in-1", packed([*reference()[:2], (20.0, 0.0, 0)]), "incomplete"),
        _replaced("rollout/in-1", packed([(20.0, 0.0, 0), *reference()[1:]]), "failed"),
        _replaced("rollout/in-1", packed([*reference()[:-1], (-60.0, 0.0, 1)])),
        _replaced("rollout/in-1", packed([*reference()[:-1], (RESET - 1, 0.0, 1)])),
        _replaced("rollout/in-1", packed([*reference()[:-1], (-60.0, math.inf, 0)])),
        _replaced("rollout/in-1", packed([*reference()[:-1], (math.nan, 0.0, 0)])),
    ],
}


@pytest.mark.parametrize(
    ("ground", "change"),
    [(ground, change) for ground, changes in REFUSED.items() for change in changes],
)
def test_results_that_do_not_hold_are_refused(ground: str, change: Any, tmp_path: Path) -> None:
    """Name the first ground that applies, and give no outcome."""
    folder = lay(tmp_path / "a", {})
    change(folder)
    bundle = bundle_at(folder)
    inspection = study().inspect(bundle)
    assert (inspection.ground, inspection.units) == (ground, ())
    assert study().outcome(bundle) is None
    assert study().score(bundle) == ground


def test_every_ground_is_declared_and_has_a_case() -> None:
    """Compare the declared grounds with the cases above, in their order."""
    declared = study().declaration
    assert declared.refusal_grounds == tuple(REFUSED)
    document = json.dumps(plan()).encode()
    assert declared.freeze_sha256s == (digest("outline"), sha256(document).hexdigest())
    assert [(unit.name, unit.parent) for unit in declared.units][::3] == [
        ("in-1", "inside"),
        ("out-2", "outside"),
    ]


def test_the_study_answers_through_the_interface(tmp_path: Path) -> None:
    """Pass the check of the admission package with accepted, open and refused results."""
    unknown = lay(tmp_path / "b", {"rollout/in-1": None})
    refused = lay(tmp_path / "c", {})
    (refused / "attempts.json").unlink()
    folders = [lay(tmp_path / "a", {}), unknown, refused]
    document = json.dumps(plan()).encode()
    assert check_adapter(lambda: BoundaryStudy(document), folders) == ()
    outcomes = [study().outcome(bundle_at(folder)) for folder in folders]
    assert [one and (one.word, one.scored_zero) for one in outcomes] == [
        ("supported", 0),
        ("undecided", 0),
        None,
    ]
    worse = lay(tmp_path / "d", {"rollout/out-1": SOUND, "rollout/in-2": packed(WRONG)})
    found = study().outcome(bundle_at(worse))
    assert found is not None and (found.word, found.scored_zero) == ("not_supported", 2)


BROKEN = packed([*reference()[:2], (20.0, 0.0, 0)])


def _bundle(folder: Path, files: dict[str, bytes | None], **states: str) -> Bundle:
    return bundle_at(lay(folder, files, **states))


def test_a_replay_agrees_within_the_tolerance_of_the_plan(tmp_path: Path) -> None:
    """Report small differences, and let the others decide."""
    first = _bundle(tmp_path / "a", {})
    assert study().compare(first, _bundle(tmp_path / "same", {})).result == "agrees"
    near = study().compare(first, _bundle(tmp_path / "b", {"rollout/in-1": packed(moved(1e-10))}))
    assert (near.result, near.deciding) == ("agrees", ())
    assert near.reported == ("rollout in-1: 6 numbers differ within the tolerance",)
    far = study().compare(first, _bundle(tmp_path / "c", {"rollout/in-1": packed(moved(1e-6))}))
    assert far.deciding == (
        "rollout in-1: 6 numbers differ beyond the tolerance",
        "in-1: the error of v differs beyond the tolerance",
    )
    cases: list[tuple[dict[str, bytes | None], dict[str, str], tuple[str, ...]]] = [
        (
            {"rollout/in-1": None},
            {},
            ("rollout in-1: complete and not_acquired", "in-1: pass and None"),
        ),
        (
            {"rollout/in-1": BROKEN},
            {"in-1": "failed"},
            ("rollout in-1: complete and failed", "in-1: pass and fail"),
        ),
        (
            {"rollout/in-1": packed([(-60.0, 0.0, 0)] * STEPS)},
            {},
            (
                "rollout in-1: other events",
                "in-1: pass and fail",
                "in-1: the error of v differs beyond the tolerance",
                "in-1: the error of w differs beyond the tolerance",
            ),
        ),
    ]
    for at, (files, states, deciding) in enumerate(cases):
        found = study().compare(first, _bundle(tmp_path / f"d{at}", files, **states))
        assert (found.result, found.deciding) == ("differs", deciding)
    short = [
        _bundle(
            tmp_path / f"s{end}",
            {"rollout/in-1": packed([*reference()[:end], (20.0, 0.0, 0)])},
            **{"in-1": "failed"},
        )
        for end in (1, 2)
    ]
    assert study().compare(*short).deciding == ("rollout in-1: another number of steps",)


def test_the_errors_of_a_replay_agree_within_the_absolute_tolerance(tmp_path: Path) -> None:
    """Let every number agree, and still tell two scores apart that differ by more."""
    channels = [{"name": name, "limit": "2", "replay_atol": "1e-9"} for name in ("v", "w")]
    wide = study(channels=channels, replay_rtol="1e-7")
    for by, result, deciding in (
        (5e-10, "agrees", ()),
        (1e-7, "differs", ("in-1: the error of w differs beyond the tolerance",)),
    ):
        held = [
            _bundle(
                tmp_path / f"{by}-{more}",
                {"rollout/in-1": packed([(v, w + 1 + more, e) for v, w, e in reference()])},
            )
            for more in (0.0, by)
        ]
        found = wide.compare(*held)
        assert (found.result, found.deciding) == (result, deciding)
    high: dict[str, bytes | None] = {
        "reference/in-1": packed([(v, -1.7e308, event) for v, _, event in reference()]),
        "rollout/in-1": packed([(v, 1.7e308, event) for v, _, event in reference()]),
    }
    same = [_bundle(tmp_path / f"high-{at}", high) for at in range(2)]
    assert study().compare(*same).result == "agrees"
    assert not ChannelError(math.inf, math.inf).is_near(ChannelError(1.0, 1.0), Fraction(1))


def test_a_replay_has_the_same_references(tmp_path: Path) -> None:
    """Notice a reference that differs, also where the rollouts and the results are the same."""
    first = _bundle(tmp_path / "a", {})
    second = _bundle(tmp_path / "b", {"reference/out-1": packed(moved(1e-9, channel=1))})
    assert study().compare(first, second).reported == (
        "reference out-1: 8 numbers differ within the tolerance",
    )
    other = _bundle(tmp_path / "c", {"reference/out-1": packed(moved(1e-6, channel=1))})
    assert study().compare(first, other).deciding == (
        "reference out-1: 8 numbers differ beyond the tolerance",
        "out-1: the error of w differs beyond the tolerance",
    )


def test_a_replay_has_the_same_model_and_report(tmp_path: Path) -> None:
    """Refuse to call results of another model a replay, and compare nothing with refused ones."""
    first, other = _bundle(tmp_path / "a", {}), lay(tmp_path / "b", {})
    _document(model_sha256=digest("others"), report_sha256=digest("another"))(other)
    found = study().compare(first, bundle_at(other))
    assert (found.result, found.deciding) == ("differs", ("another model", "another report"))
    (other / "attempts.json").unlink()
    refused = study().compare(bundle_at(other), first)
    assert refused.result == "undecided"
    assert refused.deciding == ("the first results are refused: attempts_missing",)


NUMBERS = st.one_of(
    st.floats(width=64), st.sampled_from([0.0, -0.0, 1e308, -1e308, 5e-324, math.inf, math.nan])
)


@PROFILE
@given(st.lists(st.tuples(NUMBERS, NUMBERS, st.integers(0, 1)), max_size=STEPS))
def test_a_file_gives_back_what_was_written(packets: list[Packet]) -> None:
    """Read every number bit by bit, those that are none included."""
    found = read_trajectory(packed(packets), read_boundary_plan(plan()))
    assert found is not None
    bits = [struct.pack("<dd", *state) for state in found.states]
    assert bits == [struct.pack("<dd", *packet[:2]) for packet in packets]
    assert found.events == tuple(at for at, packet in enumerate(packets) if packet[2])


FINITE = st.floats(allow_nan=False, allow_infinity=False, width=64)
PAIRS = st.lists(st.tuples(FINITE, FINITE), min_size=1, max_size=5)


@PROFILE
@given(PAIRS)
def test_the_mean_of_squares_is_exact(pairs: list[tuple[float, float]]) -> None:
    """Compare with integers over one common power of two."""
    one, other = (Trajectory(tuple((pair[at],) for pair in pairs), ()) for at in (0, 1))
    [found] = mean_squares(one, other)
    unit = 1 << 1074
    total = sum((int(Fraction(a) * unit) - int(Fraction(b) * unit)) ** 2 for a, b in pairs)
    assert found == Fraction(total, unit * unit * len(pairs))


@PROFILE
@given(PAIRS)
def test_two_replays_agree_in_both_directions(pairs: list[tuple[float, float]]) -> None:
    """Find nothing between a trajectory and itself, and the same from either side."""
    form = read_boundary_plan(plan(channels=[plan()["channels"][0]]))
    one, other = (Trajectory(tuple((pair[at],) for pair in pairs), ()) for at in (0, 1))
    assert replay_differences(one, one, form) == (0, 0)
    assert replay_differences(one, other, form) == replay_differences(other, one, form)


@pytest.mark.parametrize(
    ("atol", "rtol", "a", "b", "beyond"),
    [
        ("0.5", "0", 0.0, 0.5, 0),
        ("0.5", "0", 0.0, math.nextafter(0.5, 1), 1),
        ("0", "0.5", 1.0, 2.0, 0),
        ("0", "0.5", 1.0, math.nextafter(2.0, 3), 1),
        ("0.25", "0.5", -1.0, -2.5, 0),
    ],
)
def test_the_tolerance_is_the_sum_of_both_parts(
    atol: str, rtol: str, a: float, b: float, beyond: int
) -> None:
    """Take the relative part of the greater amount, and let the bound itself agree."""
    channels = [{"name": "v", "limit": "1", "replay_atol": atol}]
    form = read_boundary_plan(plan(channels=channels, replay_rtol=rtol))
    one, other = Trajectory(((a,),), ()), Trajectory(((b,),), ())
    assert replay_differences(one, other, form) == (1, beyond)
    assert replay_differences(other, one, form) == (1, beyond)
    near = ChannelError(1.0, 1.0).is_near(ChannelError(1.5, 1.5), Fraction(1, 2))
    assert near and not ChannelError(1.0, 1.0).is_near(ChannelError(1.5, 1.5), Fraction(49, 100))


def test_an_event_can_belong_to_any_channel(tmp_path: Path) -> None:
    """Hold the second channel to the rules of the events, and leave the first one free."""
    event = {"channel": "w", "reset": "0", "peak": "5", "greatest_shift": 1}
    good = [(90.0, float(at % 4), int(at % 4 == 0)) for at in range(STEPS)]
    files = {f"{kind}/{name}": packed(good) for kind in ("reference", "rollout") for name in NAMES}
    assert scored(lay(tmp_path / "a", files), event=event).inside == "supported"
    bad = {**files, "rollout/in-1": packed([*good[:-1], (0.0, 5.0, 0)])}
    bundle = bundle_at(lay(tmp_path / "b", bad))
    assert study(event=event).score(bundle) == "misstated_rollout"


def test_a_model_that_fails_as_predicted_everywhere_has_no_boundary(tmp_path: Path) -> None:
    """Leave the question open when every prediction came true and no point inside passed."""
    points = [{**one, "prediction": "fail"} for one in plan()["points"]]
    files = {f"rollout/{name}": packed(WRONG) for name in NAMES}
    score = scored(lay(tmp_path / "a", files), points=points)
    assert all(one.agrees for one in score.points)
    assert (score.boundary, score.inside, score.outside) == (
        "undecided",
        "not_supported",
        "not_evaluable",
    )


def test_what_is_no_number_agrees_only_with_itself() -> None:
    """Count an infinite number and none as differing beyond every tolerance."""
    form = read_boundary_plan(plan())
    one = Trajectory(((math.nan, math.inf),), ())
    assert replay_differences(one, one, form) == (0, 0)
    assert replay_differences(one, Trajectory(((0.0, -math.inf),), ()), form) == (2, 2)


def test_an_error_beyond_every_number_is_shown_as_such(tmp_path: Path) -> None:
    """Score two numbers whose distance no binary64 number can hold."""
    far = [(v, -1.7e308, event) for v, _, event in reference()]
    high = [(v, 1.7e308, event) for v, _, event in reference()]
    files = {"reference/in-1": packed(far), "rollout/in-1": packed(high)}
    assert point(scored(lay(tmp_path / "a", files)), "in-1").errors["w"] == ChannelError(
        math.inf, math.inf
    )
    # The greatest number of all is still a number.
    most = sys.float_info.max
    files = {
        "reference/in-1": packed([(v, 0.0, event) for v, _, event in reference()]),
        "rollout/in-1": packed([(v, most, event) for v, _, event in reference()]),
    }
    found = point(scored(lay(tmp_path / "b", files)), "in-1")
    assert found.errors["w"] == ChannelError(most, most)


def test_the_command_prints_the_answers(tmp_path: Path) -> None:
    """Go through all five words with files."""
    path, folder = tmp_path / "plan.json", lay(tmp_path / "a", {"rollout/in-2": None})
    path.write_text(json.dumps(plan()))
    code, report = run("scorer")
    assert (code, report["scorer_sha256"]) == (0, plan()["scorer_sha256"])
    code, report = run("declare", path)
    assert (code, report["declaration"]["name"]) == (0, "small-boundary")
    code, report = run("ask", path, folder)
    assert (code, report["status"], report["outcome"]["word"]) == (0, "accepted", "undecided")
    code, report = run("score", path, folder)
    assert (code, report["status"], report["boundary"]) == (0, "scored", "undecided")
    assert (report["inside"], report["outside"]) == ("undecided", "not_evaluable")
    none = {"pass": 0, "fail": 0, "unavailable": 0}
    assert report["table"] == {
        "inside": {"pass": {"pass": 1, "fail": 0, "unavailable": 1}, "fail": none},
        "outside": {"pass": none, "fail": {**none, "fail": 2}},
    }
    assert report["points"][2] == {
        "name": "out-1",
        "region": "outside",
        "prediction": "fail",
        "result": "fail",
        "missing": None,
        "failed": ["error of v"],
        "reference": {"state": "complete", "sha256": sha256(packed(reference())).hexdigest()},
        "rollout": {"state": "complete", "sha256": sha256(packed(WRONG)).hexdigest()},
        "errors": {
            "v": {"root_mean_square": repr(math.sqrt(9 * 9 * 6 / 8)), "greatest": "9.0"},
            "w": {"root_mean_square": "0.0", "greatest": "0.0"},
        },
        "greatest_shift": 0,
    }
    assert run("compare", path, folder, folder)[1]["status"] == "agrees"
    (folder / "attempts.json").unlink()
    assert run("score", path, folder) == (5, {"status": "refused", "ground": "attempts_missing"})
    assert run("score", path, tmp_path / "absent")[0] == 3
    assert run("score", path)[0] == 4
    path.write_text("{}")
    assert run("declare", path)[1]["code"] == "missing_field"
    output = io.StringIO()
    assert main(["ask", "--help"], output=output) == main(["-h"], output=output) == 0
    assert output.getvalue().startswith("usage: probantia-experiments boundary scorer [FILE]\n")


def test_a_plan_of_another_scorer_is_refused() -> None:
    """Bind a study to the release with which its plan was frozen."""
    with pytest.raises(DocumentError) as refused:
        study(scorer_sha256="0" * 64)
    assert refused.value.code == "another_scorer"


def test_the_command_reads_the_arguments_of_its_process(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Print to the standard output what the arguments of the process ask for."""
    monkeypatch.setattr(sys, "argv", ["boundary", "scorer"])
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["scorer_sha256"] == plan()["scorer_sha256"]
