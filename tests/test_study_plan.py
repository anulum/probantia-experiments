# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — form of the plan of a study
"""Hold the shipped JSON Schema and the reader of a plan to the same documents."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from probantia_admission.adapter import (
    Declaration,
    Inspection,
    answer_bytes,
    bundle_at,
    parse_answer,
)

from improvement_documents import Change, changed, cohort, encode, excluded
from probantia_experiments.refusal import DocumentError
from probantia_experiments.study import ImprovementStudy, scorer_sha256
from study_documents import ACCEPTED_PLANS, BROKEN_PLANS, PLANS_BEYOND, RESULTS, plan

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_ID = "probantia_experiments.improvement_plan.v1"
REVIEWED = ROOT / "schemas" / f"{SCHEMA_ID}.schema.json"
VALIDATOR = Draft202012Validator(json.loads(REVIEWED.read_text(encoding="utf-8")))


def _sound() -> Any:
    return plan(scorer_sha256())


def _code(document: Any) -> str | None:
    """Return the code with which the study refuses a plan, and nothing for a sound one."""
    try:
        ImprovementStudy(encode(document))
    except DocumentError as error:
        assert str(error) == f"{error.code}: {error.detail}"
        return error.code
    return None


@pytest.mark.parametrize("state", ["missing", "abstained", "excluded"])
def test_a_reason_counts_as_the_plan_says(tmp_path: Path, state: str) -> None:
    """Give a block that was left out the state of its reason, for each word of a plan."""
    reason: Change = {("exclusions", 2, "state"): state}
    (tmp_path / "cohort.json").write_bytes(encode(RESULTS))
    found = ImprovementStudy(encode(changed(_sound(), reason))).inspect(bundle_at(tmp_path))
    assert (found.units[0].state, found.units[0].reason) == (state, "warming_up")


def test_the_schema_is_valid_and_shipped() -> None:
    """Ship the reviewed schema byte for byte, named like the document it describes."""
    schema = json.loads(REVIEWED.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["$id"] == SCHEMA_ID
    shipped = resources.files("probantia_experiments") / "schemas/improvement_plan.v1.schema.json"
    assert shipped.read_bytes() == REVIEWED.read_bytes()


def test_a_plan_and_a_cohort_state_the_rule_in_one_form() -> None:
    """Keep the parts that both schemas have the same."""
    cohort = json.loads(
        (ROOT / "schemas/probantia_experiments.improvement_cohort.v1.schema.json").read_text(
            encoding="utf-8"
        )
    )
    own = json.loads(REVIEWED.read_text(encoding="utf-8"))["$defs"]
    for name in ("digest", "identifier", "rule", "word"):
        assert own[name] == cohort["$defs"][name]


@pytest.mark.parametrize("change", ACCEPTED_PLANS, ids=str)
def test_both_accept_a_sound_plan(change: Change) -> None:
    """Take what the schema accepts."""
    document = changed(_sound(), change)
    assert VALIDATOR.is_valid(document)
    assert _code(document) is None


@pytest.mark.parametrize(("change", "code"), BROKEN_PLANS, ids=str)
def test_both_refuse_a_broken_plan(change: Change, code: str) -> None:
    """Refuse in both what breaks a rule of one member."""
    document = changed(_sound(), change)
    assert _code(document) == code
    assert not VALIDATOR.is_valid(document)


@pytest.mark.parametrize(("change", "code"), PLANS_BEYOND, ids=str)
def test_only_the_reader_holds_members_against_each_other(change: Change, code: str) -> None:
    """Leave to the reader whether names repeat and whether the plan can support a decision."""
    document = changed(_sound(), change)
    assert _code(document) == code
    assert VALIDATOR.is_valid(document)


def _members(value: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Return the path of every member of every object in a document."""
    if isinstance(value, dict):
        own = [(*path, name) for name in value]
        return own + [found for name in value for found in _members(value[name], (*path, name))]
    if isinstance(value, list):
        return [found for at, one in enumerate(value) for found in _members(one, (*path, at))]
    return []


def test_both_close_every_object_of_a_plan() -> None:
    """Refuse the plan without any one of its members, or with one more, at every depth."""
    sound = _sound()
    others: tuple[Any, ...] = (None, [], "text", 1)
    assert not any(VALIDATOR.is_valid(other) for other in others)
    for path in _members(sound):
        lacking, further = changed(sound, {path: ...}), changed(sound, {(*path[:-1], "more"): None})
        assert _code(lacking) == "missing_field", path
        assert _code(further) == "unexpected_field", path
        assert not VALIDATOR.is_valid(lacking), path
        assert not VALIDATOR.is_valid(further), path


def test_both_count_the_epochs() -> None:
    """Take a thousand planned epochs and refuse one more."""
    epochs = [{"epoch_id": f"epoch-{at}", "block_ids": ["a", "b"]} for at in range(1001)]
    most, more = (changed(_sound(), {("epochs",): found}) for found in (epochs[:-1], epochs))
    assert _code(most) is None and VALIDATOR.is_valid(most)
    assert _code(more) == "too_many_members" and not VALIDATOR.is_valid(more)


def test_a_plan_has_as_many_blocks_as_an_answer_can_name(tmp_path: Path) -> None:
    """Name twenty thousand blocks with the longest names and reasons, and refuse one block more."""
    names = [f"{at:04d}" + "x" * 60 for at in range(1000)]
    epochs = [{"epoch_id": f"{at:02d}" + "x" * 62, "block_ids": names} for at in range(20)]
    reason = "a" * 64
    exclusions = [{"reason": reason, "state": "abstained"}]
    most = changed(_sound(), {("epochs",): epochs, ("exclusions",): exclusions})
    results = cohort([[excluded(name, reason) for name in names]] * 20, minimum_eligible_blocks=2)
    for planned, listed in zip(epochs, results["epochs"], strict=True):
        listed["epoch_id"] = planned["epoch_id"]
    (tmp_path / "cohort.json").write_bytes(encode(results))
    study = ImprovementStudy(encode(most))
    inspection = study.inspect(bundle_at(tmp_path))
    assert len(inspection.units) == 20_000 == len(study.declaration.units)
    assert parse_answer(answer_bytes(inspection), Inspection) == inspection
    assert parse_answer(answer_bytes(study.declaration), Declaration) == study.declaration
    further = [*epochs, {"epoch_id": "further", "block_ids": ["block"]}]
    assert _code(changed(most, {("epochs",): further})) == "too_many_members"


def test_a_plan_names_the_scorer_that_is_installed() -> None:
    """Refuse a plan that was frozen with another scorer, after its form was found sound."""
    assert _code(plan("0" * 64)) == "another_scorer"
    assert _code(changed(plan("0" * 64), {("name",): ""})) == "invalid_value"


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "not_json"),
        (b"[]", "wrong_type"),
        (b"\xff", "not_utf8"),
        (b'{"name": "a", "name": "a"}', "duplicate_key"),
        (b'{"name": 0.5}', "float_not_allowed"),
        (b" " * (16 * 1024 * 1024 + 1), "document_too_large"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_the_plan_must_be_strict_json(data: bytes, code: str) -> None:
    """Refuse a number that is not text, a member that stands twice and a file that is too long."""
    with pytest.raises(DocumentError) as refused:
        ImprovementStudy(data)
    assert refused.value.code == code
