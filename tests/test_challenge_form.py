# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — tests of the documents of a planted challenge
"""Hold the readers of the four documents and their JSON Schemas against each other."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from challenge_documents import SCHEMA, Sealed, draft, encoded, sealed
from improvement_documents import NO_DIGESTS, NO_NAMES, NO_WORDS, Change, changed
from probantia_experiments.challenge import check, score, seal
from probantia_experiments.refusal import DocumentError

ROOT = Path(__file__).resolve().parents[1]
KINDS = ("answers", "draft", "key", "score", "set")
VALIDATORS = {
    kind: Draft202012Validator(
        json.loads((ROOT / f"schemas/{SCHEMA}{kind}.v1.schema.json").read_text(encoding="utf-8"))
    )
    for kind in KINDS
}
NO_SHARES = ["", "0", "0.0", "1", "1.0", "0.12345", ".5", "0.5\n", "-0.5", "0,5", "5e-1"]
NOT_TEXT: list[Any] = [None, 7, True, [], {}]
#: The set that Probantia Admission keeps as its example too, and the digest that it expects.
SHARED = ROOT / "tests/planted_challenge_set.json"
SHARED_SHA256 = "7dfc57b4c8bd9698675362b6954504a00f1107d72425dc4a37eb26ce65a42e9e"


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory) -> Sealed:
    """Seal the synthetic challenge once for this file."""
    return sealed(tmp_path_factory.mktemp("challenge"))


def _sound(whole: Sealed, kind: str) -> Any:
    if kind == "draft":
        return draft()
    if kind == "answers":
        return whole.answers()
    if kind == "score":
        return _scored(whole, {})
    return json.loads({"key": whole.key, "set": whole.planted}[kind].read_bytes())


def _scored(whole: Sealed, others: dict[str, Any]) -> Any:
    """Score the challenge with some of its documents replaced."""
    folder = whole.folder.parent / "scored"
    folder.mkdir(exist_ok=True)
    paths = []
    for kind, original in (("set", whole.planted), ("key", whole.key), ("answers", None)):
        path = folder / f"{kind}.json"
        if kind in others:
            path.write_bytes(encoded(others[kind]))
        elif original is None:
            path.write_bytes(encoded(whole.answers()))
        else:
            path.write_bytes(original.read_bytes())
        paths.append(path)
    return score(*paths)


def _code(whole: Sealed, kind: str, document: Any, folder: Path) -> str:
    """Return the code with which a document is refused by the function that reads it."""
    with pytest.raises(DocumentError) as refused:
        if kind == "draft":
            path = folder / "draft.json"
            path.write_bytes(encoded(document))
            seal(path, folder / "files", folder / "new")
        else:
            _scored(whole, {kind: document})
    assert not (folder / "new").exists()
    return refused.value.code


def _each(
    kind: str, path: tuple[str | int, ...], values: Sequence[Any], code: str
) -> list[tuple[str, Change, str]]:
    return [(kind, {path: value}, code) for value in values]


def _terms(kind: str) -> list[tuple[str, Change, str]]:
    """Break each member that the draft and the set have in common."""
    noticed = ("rule", "minimum_noticed")
    return [
        *_each(kind, ("name",), NO_NAMES, "invalid_value"),
        *_each(kind, ("planter",), NO_NAMES, "invalid_value"),
        *_each(kind, ("realiser",), NO_NAMES, "invalid_value"),
        *_each(kind, ("subject",), [None, [], "text"], "wrong_type"),
        *_each(kind, ("subject", "name"), NO_NAMES, "invalid_value"),
        *_each(kind, ("subject", "sha256"), NO_DIGESTS, "invalid_value"),
        *_each(kind, ("rule",), [None, [], "text"], "wrong_type"),
        *_each(kind, ("rule", "alpha"), [*NO_SHARES, "0.5", "0.6"], "invalid_value"),
        *_each(kind, ("rule", "maximum_false_alarms"), NO_SHARES, "invalid_value"),
        *_each(kind, noticed, [None, [], "text"], "wrong_type"),
        *_each(kind, noticed, [{}, {f"class_{at}": "0.5" for at in range(65)}], "invalid_value"),
        *_each(kind, noticed, [{word: "0.5"} for word in NO_WORDS], "invalid_value"),
        *_each(kind, (*noticed, "wrong_unit"), NO_SHARES, "invalid_value"),
        *_each(kind, (*noticed, "wrong_unit"), NOT_TEXT, "wrong_type"),
    ]


BROKEN: list[tuple[str, Change, str]] = [
    *(
        case
        for kind in ("answers", "draft", "key", "set")
        for case in _each(kind, ("schema_id",), [f"{SCHEMA}{kind}.v2", ""], "invalid_value")
    ),
    *_terms("draft"),
    *_terms("set"),
    *_each("draft", ("files",), [None, {}, "text"], "wrong_type"),
    *_each("draft", ("files", 0, "file"), [*NO_NAMES, "../set.json"], "invalid_value"),
    *_each("draft", ("files", 0, "recipe"), NO_NAMES, "invalid_value"),
    *_each("draft", ("files", 0, "defect"), NO_WORDS, "invalid_value"),
    *_each("draft", ("files", 0, "defect"), [7, True, [], {}], "wrong_type"),
    *_each("set", ("cases",), [None, {}, "text"], "wrong_type"),
    *_each("set", ("cases", 0), NO_DIGESTS, "invalid_value"),
    *_each("set", ("cases", 1), NOT_TEXT, "wrong_type"),
    *_each("set", ("commitment_sha256",), NO_DIGESTS, "invalid_value"),
    *_each("key", ("salt",), NO_DIGESTS, "invalid_value"),
    *_each("key", ("cases",), [None, {}, "text"], "wrong_type"),
    *_each("key", ("cases", 0, "sha256"), NO_DIGESTS, "invalid_value"),
    *_each("key", ("cases", 0, "recipe"), NO_NAMES, "invalid_value"),
    *_each("key", ("cases", 0, "defect"), NO_WORDS, "invalid_value"),
    *_each("answers", ("set_sha256",), NO_DIGESTS, "invalid_value"),
    *_each("answers", ("runner",), NO_NAMES, "invalid_value"),
    *_each("answers", ("answers",), [None, {}, "text"], "wrong_type"),
    *_each("answers", ("answers", 0, "sha256"), NO_DIGESTS, "invalid_value"),
    *_each(
        "answers", ("answers", 0, "answer"), ["", "refused\n", "held", "Refused"], "invalid_value"
    ),
    *_each("answers", ("answers", 0, "answer"), NOT_TEXT, "wrong_type"),
]


@pytest.mark.parametrize("kind", KINDS)
def test_each_schema_is_valid_and_shipped(whole: Sealed, kind: str) -> None:
    """Ship every reviewed schema byte for byte, and accept the sound document by it."""
    reviewed = ROOT / f"schemas/{SCHEMA}{kind}.v1.schema.json"
    schema = json.loads(reviewed.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["$id"] == f"{SCHEMA}{kind}.v1"
    shipped = (
        resources.files("probantia_experiments")
        / f"schemas/planted_challenge_{kind}.v1.schema.json"
    )
    assert shipped.read_bytes() == reviewed.read_bytes()
    assert VALIDATORS[kind].is_valid(_sound(whole, kind))


@pytest.mark.parametrize(("kind", "change", "code"), BROKEN, ids=str)
def test_both_refuse_a_broken_document(
    whole: Sealed, tmp_path: Path, kind: str, change: Change, code: str
) -> None:
    """Refuse in both what breaks a rule of one member."""
    document = changed(_sound(whole, kind), change)
    assert _code(whole, kind, document, tmp_path) == code
    assert not VALIDATORS[kind].is_valid(document)


def _members(value: Any, path: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Return the path of every member of every closed object, one entry of each list."""
    if isinstance(value, dict):
        own = [(*path, name) for name in value]
        return own + [found for name in value for found in _members(value[name], (*path, name))]
    return _members(value[0], (*path, 0)) if isinstance(value, list) and value else []


@pytest.mark.parametrize("kind", ["answers", "draft", "key", "set"])
def test_both_close_every_object(whole: Sealed, tmp_path: Path, kind: str) -> None:
    """Refuse a document without any one of its members, or with one more, at every depth."""
    sound = _sound(whole, kind)
    for path in _members(sound):
        if path[:-1] == ("rule", "minimum_noticed"):
            continue  # its members are the classes, which the planter names
        lacking, further = changed(sound, {path: ...}), changed(sound, {(*path[:-1], "more"): None})
        assert _code(whole, kind, lacking, tmp_path) == "missing_field", path
        assert _code(whole, kind, further, tmp_path) == "unexpected_field", path
        assert not VALIDATORS[kind].is_valid(lacking), path
        assert not VALIDATORS[kind].is_valid(further), path
    others: tuple[Any, ...] = (None, [], "text", 1)
    for other in others:
        assert _code(whole, kind, other, tmp_path) == "wrong_type"


def test_only_the_readers_compare_the_members(whole: Sealed, tmp_path: Path) -> None:
    """Leave to the readers what no schema can state."""
    planted, key, answers = (_sound(whole, kind) for kind in ("set", "key", "answers"))
    beyond: list[tuple[str, Change, str]] = [
        ("draft", {("files", 1, "file"): "sound-0.json"}, "duplicate_name"),
        ("draft", {("files", 0, "defect"): "unnamed_class"}, "invalid_value"),
        ("draft", {("files", 0, "recipe"): "wrong_unit-1"}, "invalid_value"),
        ("draft", {("files",): draft()["files"][3:]}, "too_few_recipes"),
        ("draft", {("files",): draft()["files"][:-4]}, "too_few_recipes"),
        ("set", {("cases",): planted["cases"][::-1]}, "invalid_value"),
        ("key", {("cases", 1): key["cases"][0]}, "duplicate_name"),
        ("key", {("cases",): key["cases"][::-1]}, "another_key"),
        ("answers", {("answers", 1): answers["answers"][0]}, "duplicate_name"),
        ("answers", {("answers", 0): ...}, "cases_differ"),
        ("answers", {("answers", 0, "sha256"): "0" * 64}, "cases_differ"),
        ("answers", {("set_sha256",): "0" * 64}, "another_set"),
    ]
    for kind, change, code in beyond:
        document = changed(_sound(whole, kind), change)
        assert _code(whole, kind, document, tmp_path) == code, change
        assert VALIDATORS[kind].is_valid(document), change


def test_both_count_the_files_and_the_classes(whole: Sealed, tmp_path: Path) -> None:
    """Take ten thousand files and sixty-four classes, and refuse one file more."""
    classes = [f"class_{at}" for at in range(64)]
    files = [
        {"file": f"f-{at}", "recipe": f"r-{at}", "defect": [*classes, None][at % 65]}
        for at in range(10_001)
    ]
    rule = {**draft()["rule"], "minimum_noticed": dict.fromkeys(classes, "0.5")}
    most, more = (
        changed(draft(), {("rule",): rule, ("files",): found}) for found in (files[:-1], files)
    )
    assert VALIDATORS["draft"].is_valid(most) and not VALIDATORS["draft"].is_valid(more)
    assert _code(whole, "draft", more, tmp_path) == "too_many_members"
    (tmp_path / "draft.json").write_bytes(encoded(most))
    with pytest.raises(FileNotFoundError):  # the draft is sound, and none of its files is there
        seal(tmp_path / "draft.json", tmp_path / "files", tmp_path / "new")


def test_the_set_that_the_admission_reads_is_one_of_this_package(tmp_path: Path) -> None:
    """Make the ten files of the shared set again and hold them against it."""
    cases = tmp_path / "cases"
    cases.mkdir()
    (tmp_path / "set.json").write_bytes(SHARED.read_bytes())
    scores = ("0.5", "0.25", "0.75", "0.125", "0.625")
    for rows in range(1, 6):
        listed = "".join(f"{row},{scores[row - 1]}\n" for row in range(1, rows + 1))
        for lost in ("", "0,\n"):
            data = f"target,score\n{lost}{listed}".encode()
            (cases / hashlib.sha256(data).hexdigest()).write_bytes(data)
    assert check(tmp_path) == SHARED_SHA256
    assert hashlib.sha256(SHARED.read_bytes()).hexdigest() == SHARED_SHA256
    assert VALIDATORS["set"].is_valid(json.loads(SHARED.read_bytes()))
