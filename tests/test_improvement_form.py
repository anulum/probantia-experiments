# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — form of the cohort and score documents
"""Hold the shipped JSON Schemas and the reader to the same accepted and refused documents."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from improvement_documents import (
    ACCEPTED,
    ARMS,
    BEYOND,
    BROKEN,
    SOUND,
    Change,
    changed,
    cohort,
    encode,
    of_values,
)
from probantia_experiments.improvement import score
from probantia_experiments.refusal import DocumentError

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("improvement_cohort", "improvement_score")


def _schema(name: str) -> dict[str, Any]:
    """Return a schema of the repository."""
    path = ROOT / "schemas" / f"probantia_experiments.{name}.v1.schema.json"
    schema: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return schema


COHORT, SCORE = (Draft202012Validator(_schema(name)) for name in NAMES)


def _code(data: bytes) -> str | None:
    """Return the code with which the reader refuses a document, and nothing for a sound one."""
    try:
        score(data)
    except DocumentError as error:
        assert str(error) == f"{error.code}: {error.detail}"
        return error.code
    return None


def _members(value: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Return the path of every member of every object in a document."""
    if isinstance(value, dict):
        own = [(*path, name) for name in value]
        return own + [found for name in value for found in _members(value[name], (*path, name))]
    if isinstance(value, list):
        return [found for at, one in enumerate(value) for found in _members(one, (*path, at))]
    return []


@pytest.mark.parametrize("name", NAMES)
def test_the_schemas_are_valid_and_shipped(name: str) -> None:
    """Ship the reviewed schema byte for byte, named like the documents it describes."""
    schema = _schema(name)
    Draft202012Validator.check_schema(schema)
    assert schema["$id"] == f"probantia_experiments.{name}.v1"
    reviewed = ROOT / "schemas" / f"{schema['$id']}.schema.json"
    shipped = resources.files("probantia_experiments") / f"schemas/{name}.v1.schema.json"
    assert shipped.read_bytes() == reviewed.read_bytes()


@pytest.mark.parametrize("change", ACCEPTED, ids=str)
def test_both_accept_a_sound_cohort(change: Change) -> None:
    """Score what the schema accepts."""
    document = changed(SOUND, change)
    assert COHORT.is_valid(document)
    assert _code(encode(document)) is None


@pytest.mark.parametrize(("change", "code"), BROKEN, ids=str)
def test_both_refuse_a_broken_cohort(change: Change, code: str) -> None:
    """Refuse in both what breaks a rule of one member."""
    document = changed(SOUND, change)
    assert _code(encode(document)) == code
    assert not COHORT.is_valid(document)


@pytest.mark.parametrize(("change", "code"), BEYOND, ids=str)
def test_only_the_reader_compares_names(change: Change, code: str) -> None:
    """Leave to the reader whether names repeat and whether a block has those of the rule."""
    document = changed(SOUND, change)
    assert _code(encode(document)) == code
    assert COHORT.is_valid(document)


def test_both_close_every_object_of_a_cohort() -> None:
    """Refuse the document without any one of its members, or with one more, at every depth."""
    others: tuple[object, ...] = (None, [], "text", 1)
    assert not any(COHORT.is_valid(other) for other in others)
    for path in _members(SOUND):
        lacking, further = changed(SOUND, {path: ...}), changed(SOUND, {(*path[:-1], "more"): None})
        assert _code(encode(lacking)) == "missing_field", path
        assert _code(encode(further)) == "unexpected_field", path
        assert not COHORT.is_valid(further), path
        # The schema cannot know which arms the rule names.
        assert COHORT.is_valid(lacking) == (path[-1] in ARMS), path


def test_both_count_the_epochs_and_the_blocks() -> None:
    """Take a thousand epochs or blocks and refuse one more."""
    empty = [{"epoch_id": f"epoch-{at}", "blocks": []} for at in range(1001)]
    block = {"excluded_for": "lost", "improvements": None, "samples": None}
    blocks = [{"block_id": f"block-{at}", **block} for at in range(1001)]
    for path, members in ((("epochs",), empty), (("epochs", 0, "blocks"), blocks)):
        most, more = changed(SOUND, {path: members[:-1]}), changed(SOUND, {path: members})
        assert _code(encode(most)) is None and COHORT.is_valid(most)
        assert _code(encode(more)) == "too_many_members" and not COHORT.is_valid(more)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "not_json"),
        (b"[]", "wrong_type"),
        (b"null", "wrong_type"),
        (b"\xff", "not_utf8"),
        (b"\xef\xbb\xbf{}", "byte_order_mark"),
        (encode(SOUND).replace(b'"margin": "0.03"', b'"margin": 0.03'), "float_not_allowed"),
        (encode(SOUND).replace(b'"alpha"', b'"margin": "1", "alpha"'), "duplicate_key"),
        (encode(SOUND).replace(b'"0.05"', b"NaN"), "non_finite_number"),
        (encode(SOUND).replace(b'"0.05"', b"-Infinity"), "non_finite_number"),
        (encode(SOUND) + b" " * 16 * 1024 * 1024, "document_too_large"),
    ],
    ids=lambda value: value if isinstance(value, str) else "",
)
def test_the_file_must_be_strict_json(data: bytes, code: str) -> None:
    """Refuse a number that is not text, a second spelling and a file that is too long."""
    assert _code(data) == code


def test_a_refusal_names_the_place_and_not_the_content() -> None:
    """Point at the member without repeating what stands there."""
    path = ("epochs", 1, "blocks", 0, "improvements", "trend", "long")
    with pytest.raises(DocumentError) as refused:
        score(encode(changed(SOUND, {path: "secret"})))
    assert str(refused.value) == (
        "invalid_value: the cohort.epochs[1].blocks[0].improvements.trend.long has an invalid form"
    )


@pytest.mark.parametrize(
    "document",
    [
        SOUND,
        cohort([]),
        of_values("1"),
        of_values("-1", "0.00000000000000000001"),
        of_values("123456789012345", "-0.1", "7"),
    ],
)
def test_the_score_has_the_form_of_its_schema(document: Any) -> None:
    """Return what the schema describes, with every object closed."""
    environment = {"implementation": "CPython", "machine": "x86_64", "python": "3.13.1"}
    record = {
        "schema_id": "probantia_experiments.improvement_score.v1",
        "status": "scored",
        **score(encode(document)),
        "numeric_environment": environment,
    }
    assert [error.message for error in SCORE.iter_errors(record)] == []
    for path in _members(record):
        assert not SCORE.is_valid(changed(record, {(*path[:-1], "further"): None})), path
        assert not SCORE.is_valid(changed(record, {path: ...})), path
