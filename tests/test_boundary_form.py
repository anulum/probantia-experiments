# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — tests of the documents of a boundary study
"""Compare the readers of the plan and of the attempts with their hosted schemas."""

from __future__ import annotations

import hashlib
import json
from fractions import Fraction
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from probantia_admission.adapter import bundle_at

from boundary_documents import Document, changed, digest, lay, packed, plan, reference
from probantia_experiments._boundary_plan import MAX_STEPS, read_boundary_plan
from probantia_experiments.boundary import BoundaryStudy
from probantia_experiments.refusal import DocumentError

SCHEMAS = Path(__file__).resolve().parents[1] / "schemas"
STEMS = ("boundary_plan", "boundary_attempts", "boundary_score")


def schema(stem: str) -> dict[str, Any]:
    """Return one hosted schema."""
    path = SCHEMAS / f"probantia_experiments.{stem}.v1.schema.json"
    found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return found


PLAN = Draft202012Validator(schema("boundary_plan"))
ATTEMPTS = Draft202012Validator(schema("boundary_attempts"))
SCORE = Draft202012Validator(schema("boundary_score"))


@pytest.mark.parametrize("stem", STEMS)
def test_the_schemas_are_valid_and_shipped(stem: str) -> None:
    """Ship the reviewed schema byte for byte."""
    Draft202012Validator.check_schema(schema(stem))
    shipped = resources.files("probantia_experiments") / f"schemas/{stem}.v1.schema.json"
    hosted = SCHEMAS / f"probantia_experiments.{stem}.v1.schema.json"
    assert shipped.read_bytes() == hosted.read_bytes()


def test_the_plan_is_read_member_by_member() -> None:
    """Read the exact numbers of the limits and the nearest binary64 number of the reset."""
    PLAN.validate(plan())
    read = read_boundary_plan(plan())
    assert [(one.name, one.limit, one.replay_atol) for one in read.channels] == [
        ("v", Fraction(2), Fraction(1, 10**9)),
        ("w", Fraction(1, 2), Fraction(1, 10**8)),
    ]
    assert (read.event.channel, read.event.reset, read.event.peak) == (0, -70.6, 20.0)
    assert (read.event.greatest_shift, read.replay_rtol) == (1, Fraction(1, 10**10))


def test_a_plan_may_use_every_bound() -> None:
    """Take the greatest number of steps, and as many required passes as there are points inside."""
    assert read_boundary_plan(plan(steps=MAX_STEPS)).steps == MAX_STEPS
    points = [{**one, "region": "inside"} for one in plan()["points"][:3]] + plan()["points"][3:]
    assert read_boundary_plan(plan(points=points, required_inside_passes=3)).points[2].region == (
        "inside"
    )
    with pytest.raises(DocumentError):
        read_boundary_plan(plan(points=points[1:], required_inside_passes=3))


#: A place in the plan, what stands there instead, the code, and whether the schema sees it as well.
WRONG: dict[str, tuple[tuple[str | int, ...], Any, str, bool]] = {
    "another schema": (("schema_id",), "x", "invalid_value", True),
    "a name with a space": (("name",), "a b", "invalid_value", True),
    "a freeze twice": (("earlier_freeze_sha256s",), ["0" * 64] * 2, "duplicate_name", True),
    "no digest": (("scorer_sha256",), "0", "invalid_value", True),
    "no step": (("steps",), 0, "invalid_value", True),
    "too many steps": (("steps",), MAX_STEPS + 1, "invalid_value", True),
    "a step that is none": (("steps",), True, "wrong_type", True),
    "a negative limit": (("channels", 0, "limit"), "-1", "invalid_value", True),
    "a limit that is no text": (("channels", 0, "limit"), 2, "wrong_type", True),
    "a channel twice": (("channels", 1, "name"), "v", "duplicate_name", False),
    "too many channels": (("channels",), [{}] * 17, "too_many_members", True),
    "an event without a channel": (("event", "channel"), "u", "invalid_value", False),
    "a reset on the peak": (("event", "reset"), "20", "invalid_value", False),
    "a negative shift": (("event", "greatest_shift"), -1, "invalid_value", True),
    "a tolerance that is none": (("replay_rtol",), "1e", "invalid_value", True),
    "an unknown region": (("points", 0, "region"), "beside", "invalid_value", True),
    "an unknown prediction": (("points", 0, "prediction"), "maybe", "invalid_value", True),
    "a point twice": (("points", 1, "name"), "in-1", "duplicate_name", False),
    "no point": (("points",), [], "invalid_value", True),
    "no point outside": (("points",), plan()["points"][:2], "invalid_value", False),
    "no point inside": (("points",), plan()["points"][2:], "invalid_value", False),
    "no pass required": (("required_inside_passes",), 0, "invalid_value", True),
    "more passes than points": (("required_inside_passes",), 3, "invalid_value", False),
}


@pytest.mark.parametrize("name", WRONG)
def test_what_is_wrong_with_a_plan_has_a_code(name: str) -> None:
    """Refuse one fault at a time, and compare with the schema."""
    place, value, code, by_schema = WRONG[name]
    document = changed(plan(), place, value)
    with pytest.raises(DocumentError) as refused:
        read_boundary_plan(document)
    assert refused.value.code == code
    assert PLAN.is_valid(document) != by_schema


def _objects(value: Any, place: tuple[str | int, ...] = ()) -> list[tuple[str | int, ...]]:
    """Return the place of every object in a document."""
    if not isinstance(value, dict | list):
        return []
    steps = value if isinstance(value, dict) else range(len(value))
    here = [place] if isinstance(value, dict) else []
    return [*here, *(one for step in steps for one in _objects(value[step], (*place, step)))]


def _at(document: Document, place: tuple[str | int, ...]) -> Document:
    found: Any = document
    for step in place:
        found = found[step]
    inside: Document = found
    return inside


def test_both_require_every_member_of_the_plan() -> None:
    """Take every member away and add one, at every place."""
    for place in _objects(plan()):
        for name in _at(plan(), place):
            document = plan()
            del _at(document, place)[name]
            with pytest.raises(DocumentError) as refused:
                read_boundary_plan(document)
            assert refused.value.code == "missing_field"
            assert not PLAN.is_valid(document)
        document = plan()
        _at(document, place)["more"] = 1
        with pytest.raises(DocumentError) as refused:
            read_boundary_plan(document)
        assert refused.value.code == "unexpected_field"
        assert not PLAN.is_valid(document)


def test_both_require_every_member_of_the_attempts(tmp_path: Path) -> None:
    """Take every member of the attempts away and add one, at every place."""
    study = BoundaryStudy(json.dumps(plan()).encode())
    folder = lay(tmp_path / "a", {"rollout/in-1": None})
    path = folder / "attempts.json"
    whole: Document = json.loads(path.read_text(encoding="utf-8"))
    ATTEMPTS.validate(whole)
    assert study.inspect(bundle_at(folder)).ground is None
    broken = []
    for place in _objects(whole):
        for name in (*_at(whole, place), "more"):
            document: Document = json.loads(json.dumps(whole))
            inside = _at(document, place)
            inside[name] = None if name == "more" else inside.pop(name)
            if name != "more":
                del inside[name]
            broken.append(document)
    assert len(broken) > 20
    for document in broken:
        path.write_text(json.dumps(document), encoding="utf-8")
        assert study.inspect(bundle_at(folder)).ground == "attempts_refused"
        assert not ATTEMPTS.is_valid(document)


def test_every_score_has_the_hosted_form(tmp_path: Path) -> None:
    """Write scores with every kind of point, and find no member that the schema does not require."""
    study = BoundaryStudy(json.dumps(plan()).encode())
    broken = packed([*reference()[:3], (20.0, 0.0, 0)])
    large = packed([(v, 1.7e308, event) for v, _, event in reference()])
    small = packed([(v, -1.7e308, event) for v, _, event in reference()])
    folders = [
        lay(tmp_path / "plain", {}),
        lay(tmp_path / "gaps", {"rollout/in-1": None, "reference/in-2": None}),
        lay(tmp_path / "failed", {"rollout/in-1": broken}, **{"in-1": "failed"}),
        lay(tmp_path / "short", {"rollout/in-1": b""}, **{"in-1": "incomplete"}),
        lay(tmp_path / "far", {"rollout/in-1": large, "reference/in-1": small}),
        lay(tmp_path / "other", {"rollout/in-1": packed([(-60.0, 0.0, 0)] * 8)}),
    ]
    for folder in folders:
        document = study.score_document(bundle_at(folder))
        assert isinstance(document, dict)
        SCORE.validate(document)
        for place in _objects(document):
            if place[-1:] == ("errors",):
                continue
            for name in (*_at(document, place), "more"):
                other: Document = json.loads(json.dumps(document))
                inside = _at(other, place)
                inside[name] = None
                if name != "more":
                    del inside[name]
                assert not SCORE.is_valid(other), (place, name)


def test_a_score_names_what_it_rests_on(tmp_path: Path) -> None:
    """Find the digest of every file, those of the plan and of the scorer in the document."""
    data = json.dumps(plan()).encode()
    folder = lay(tmp_path / "a", {"rollout/in-1": None})
    found: Any = BoundaryStudy(data).score_document(bundle_at(folder))
    assert found["plan_sha256"] == hashlib.sha256(data).hexdigest()
    assert found["scorer_sha256"] == plan()["scorer_sha256"]
    assert (found["model_sha256"], found["report_sha256"]) == (digest("weights"), digest("report"))
    for point in found["points"]:
        for kind in ("reference", "rollout"):
            path = folder / kind / point["name"]
            held = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
            assert point[kind]["sha256"] == held
            assert (point[kind]["state"] == "complete") == (held is not None)
