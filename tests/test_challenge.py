# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — tests of planted challenges
"""Seal challenges in real folders, hold bundles against their sets and score answers."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from challenge_documents import CLASSES, RECIPES, TWICE, Sealed, draft, encoded, sealed, written
from improvement_documents import Change, changed
from probantia_experiments._strict_json import canonical_bytes
from probantia_experiments.challenge import MAX_CASE_BYTES, check, score, seal
from probantia_experiments.refusal import DocumentError

MIB = 1024 * 1024


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory) -> Sealed:
    """Seal the synthetic challenge once for the tests that only read it."""
    return sealed(tmp_path_factory.mktemp("challenge"))


def _scored(challenge: Sealed, folder: Path, answers: Any) -> dict[str, Any]:
    path = folder / "answers.json"
    path.write_bytes(encoded(answers))
    return score(challenge.planted, challenge.key, path)


def _refusal(folder: Path) -> str:
    """Return the code with which a bundle is refused."""
    with pytest.raises(DocumentError) as refused:
        check(folder)
    return refused.value.code


def test_a_challenge_goes_from_its_draft_to_its_score(tmp_path: Path) -> None:
    """Seal, check and score with as few recipes as can hold: five at one half and a level of 0.05.

    This test shares nothing with the others, so what breaks the sealing fails here and not before it.
    """
    challenge = sealed(tmp_path, draft(5))
    assert check(challenge.folder / "bundle") == challenge.set_sha256
    found = _scored(challenge, tmp_path, challenge.answers())
    assert (found["outcome"], found["without_defect"]["recipes"]) == ("held", 5)


def test_what_is_handed_over_tells_nothing(whole: Sealed) -> None:
    """Find each file under its digest, and in the set neither a recipe, a file nor a number."""
    bundle = whole.folder / "bundle"
    planted = json.loads(whole.planted.read_bytes())
    assert (
        planted["cases"]
        == sorted(whole.recipes)
        == sorted(p.name for p in (bundle / "cases").iterdir())
    )
    for case in planted["cases"]:
        assert sha256((bundle / "cases" / case).read_bytes()).hexdigest() == case
    text = whole.planted.read_text(encoding="utf-8")
    assert not [name for name in whole.recipes.values() if name in text]
    assert not [entry["file"] for entry in draft()["files"] if entry["file"] in text]
    assert {name: planted[name] for name in ("name", "subject", "planter", "realiser", "rule")} == {
        name: draft()[name] for name in ("name", "subject", "planter", "realiser", "rule")
    }
    assert sorted(p.name for p in whole.folder.iterdir()) == ["bundle", "key.json"]
    assert sorted(p.name for p in bundle.iterdir()) == ["cases", "set.json"]


def test_the_key_says_what_every_case_is(whole: Sealed) -> None:
    """Bind the key by the digest of its canonical form, which is the form in which it is written."""
    planted, data = json.loads(whole.planted.read_bytes()), whole.key.read_bytes()
    key = json.loads(data)
    assert planted["commitment_sha256"] == sha256(data).hexdigest()
    assert data == canonical_bytes(key)
    assert whole.set_sha256 == sha256(whole.planted.read_bytes()).hexdigest()
    assert {one["sha256"]: (one["recipe"], one["defect"]) for one in key["cases"]} == {
        case: (whole.recipes[case], whole.defects[case]) for case in whole.recipes
    }


def test_only_the_owner_can_open_what_is_sealed(whole: Sealed) -> None:
    """Give no right to the group or to others, on the key and on every folder."""
    paths = [whole.folder, *whole.folder.rglob("*")]
    assert {path.stat().st_mode & 0o777 for path in paths if path.is_dir()} == {0o700}
    assert {path.stat().st_mode & 0o777 for path in paths if path.is_file()} == {0o600}


def test_every_key_has_a_salt_of_its_own(tmp_path: Path) -> None:
    """Seal one draft twice, and find two keys and two sets over the same cases."""
    path, files = written(tmp_path, draft())
    digests = [seal(path, files, tmp_path / name) for name in ("first", "second")]
    first, second = (
        json.loads((tmp_path / name / "key.json").read_bytes()) for name in ("first", "second")
    )
    assert digests[0] != digests[1]
    assert first["cases"] == second["cases"] and first["salt"] != second["salt"]


def test_a_check_without_a_mistake_holds(whole: Sealed, tmp_path: Path) -> None:
    """State the whole score of right answers."""
    held = {"recipes": RECIPES, "right": RECIPES, "wrong": [], "finding": "held"}
    answers = whole.answers()
    assert _scored(whole, tmp_path, answers) == {
        "schema_id": "probantia_experiments.planted_challenge_score.v1",
        "status": "scored",
        "set_sha256": whole.set_sha256,
        "commitment_sha256": sha256(whole.key.read_bytes()).hexdigest(),
        "answers_sha256": sha256(canonical_bytes(answers)).hexdigest(),
        "outcome": "held",
        "classes": {name: held for name in CLASSES},
        "without_defect": held,
        "unanswered": 0,
        "separate_runner": True,
    }


@pytest.mark.parametrize(
    ("wrong", "finding"),
    [(0, "held"), (1, "undecided"), (6, "undecided"), (7, "failed")],
)
@pytest.mark.parametrize("kind", ["sound", *CLASSES])
def test_the_number_of_wrong_recipes_decides(
    whole: Sealed, tmp_path: Path, kind: str, wrong: int, finding: str
) -> None:
    """Count wrong recipes of one class; at one half seven of seven decide and six do not."""
    said = "refused" if kind == "sound" else "accepted"
    names = [f"{kind}-{at}" for at in range(wrong)]
    found = _scored(whole, tmp_path, whole.answers(dict.fromkeys(names, said)))
    entry = found["without_defect"] if kind == "sound" else found["classes"][kind]
    assert entry == {"recipes": 7, "right": 7 - wrong, "wrong": names, "finding": finding}
    assert found["outcome"] == finding
    others = [found["without_defect"], *found["classes"].values()]
    assert [one["finding"] for one in others].count("held") == (3 if finding == "held" else 2)


def test_the_level_of_a_failure_is_divided_by_the_questions(tmp_path: Path) -> None:
    """Leave a class open whose five recipes are all wrong: 1/32 is below 0.05, and three times it is not."""
    challenge = sealed(tmp_path, draft(5))
    wrong = {f"swapped_sign-{at}": "accepted" for at in range(5)}
    found = _scored(challenge, tmp_path, challenge.answers(wrong))
    assert found["classes"]["swapped_sign"]["right"] == 0
    assert found["classes"]["swapped_sign"]["finding"] == found["outcome"] == "undecided"


def test_a_refused_draft_says_how_many_recipes_are_needed(tmp_path: Path) -> None:
    """Ask for more than half, first of the files without a defect and then of one class."""
    stated = draft()
    path, files = written(tmp_path, stated)
    changes: list[tuple[Change, str]] = [
        (
            {("rule", "maximum_false_alarms"): "0.2"},
            "7 recipes without a defect, and the rule needs 14",
        ),
        (
            {("rule", "minimum_noticed", "wrong_unit"): "0.9"},
            "7 recipes of one class, and the rule needs 29",
        ),
        (
            {("rule", "minimum_noticed", "wrong_unit"): "0.9999"},
            "7 recipes of one class, and the rule needs 10001",
        ),
    ]
    for change, detail in changes:
        path.write_bytes(encoded(changed(stated, change)))
        with pytest.raises(DocumentError) as refused:
            seal(path, files, tmp_path / "new")
        assert (refused.value.code, refused.value.detail) == ("too_few_recipes", detail)


def test_a_failure_goes_before_what_is_undecided(whole: Sealed, tmp_path: Path) -> None:
    """Fail as a whole when one class failed and another one is undecided."""
    wrong = {f"swapped_sign-{at}": "accepted" for at in range(7)} | {"wrong_unit-3": "accepted"}
    found = _scored(whole, tmp_path, whole.answers(wrong))
    findings = {name: entry["finding"] for name, entry in found["classes"].items()}
    assert findings == {"swapped_sign": "failed", "wrong_unit": "undecided"}
    assert (found["outcome"], found["without_defect"]["finding"]) == ("failed", "held")


@pytest.mark.parametrize(("said", "unanswered"), [("accepted", 0), ("unanswered", 1)])
def test_a_recipe_is_right_only_in_every_file(
    whole: Sealed, tmp_path: Path, said: str, unanswered: int
) -> None:
    """Miss one of the two files of a recipe, and count the recipe as missed once."""
    answers = whole.answers()
    missed = next(
        at for at, one in enumerate(answers["answers"]) if whole.recipes[one["sha256"]] == TWICE
    )
    found = _scored(whole, tmp_path, changed(answers, {("answers", missed, "answer"): said}))
    assert found["classes"]["wrong_unit"]["wrong"] == [TWICE]
    assert (found["classes"]["wrong_unit"]["right"], found["unanswered"]) == (6, unanswered)


def test_a_file_without_an_answer_counts_against_the_check(whole: Sealed, tmp_path: Path) -> None:
    """Take silence as no answer, with a defect and without one."""
    wrong = {"sound-2": "unanswered", "swapped_sign-2": "unanswered"}
    found = _scored(whole, tmp_path, whole.answers(wrong))
    assert found["without_defect"]["wrong"] == ["sound-2"]
    assert found["classes"]["swapped_sign"]["wrong"] == ["swapped_sign-2"]
    assert found["unanswered"] == 2


@pytest.mark.parametrize(
    ("runner", "separate"), [("planter", False), ("realiser", False), ("runner", True)]
)
def test_the_score_says_whether_somebody_else_ran_the_check(
    whole: Sealed, tmp_path: Path, runner: str, separate: bool
) -> None:
    """Compare the runner with who planted the defects and who made the files."""
    found = _scored(whole, tmp_path, whole.answers(runner=runner))
    assert found["separate_runner"] is separate


def test_a_whole_bundle_has_the_digest_that_the_answers_name(tmp_path: Path) -> None:
    """Accept what was sealed, also when it was copied to another place."""
    challenge = sealed(tmp_path)
    moved = (challenge.folder / "bundle").rename(tmp_path / "received")
    assert check(moved) == challenge.set_sha256


def test_a_bundle_with_other_files_is_refused(tmp_path: Path) -> None:
    """Notice a file too many, one with other bytes, one that is a link and one that is missing."""
    bundle = sealed(tmp_path).folder / "bundle"
    [first, second, *_] = sorted((bundle / "cases").iterdir())
    further = bundle / "cases/further"
    further.write_bytes(b"")
    assert _refusal(bundle) == "cases_differ"
    further.unlink()
    data = first.read_bytes()
    first.write_bytes(b"other")
    assert _refusal(bundle) == "cases_differ"
    first.write_bytes(data)
    kept = second.rename(tmp_path / "kept")
    assert _refusal(bundle) == "cases_differ"
    second.symlink_to(kept)
    assert _refusal(bundle) == "not_regular_file"
    second.unlink()
    kept.rename(second)
    with second.open("wb") as grown:
        grown.truncate(16 * MIB + 1)
    assert _refusal(bundle) == "document_too_large"


def test_a_digest_counts_to_its_last_digit(tmp_path: Path) -> None:
    """Refuse a file whose name and place in the set differ from its digest in the last digit alone."""
    bundle = sealed(tmp_path).folder / "bundle"
    planted = json.loads((bundle / "set.json").read_bytes())
    case = planted["cases"][0]
    other = case[:-1] + ("0" if case[-1] != "0" else "1")
    (bundle / "cases" / case).rename(bundle / "cases" / other)
    (bundle / "set.json").write_bytes(encoded(changed(planted, {("cases", 0): other})))
    assert _refusal(bundle) == "cases_differ"


def test_a_set_has_one_to_sixty_four_classes(tmp_path: Path) -> None:
    """Hold the number of classes in a set, before anybody knows which of them its key uses."""
    bundle = sealed(tmp_path).folder / "bundle"
    planted = json.loads((bundle / "set.json").read_bytes())
    for number, whole_set in ((0, False), (1, True), (64, True), (65, False)):
        classes = {f"class_{at}": "0.5" for at in range(number)}
        change: Change = {("rule", "minimum_noticed"): classes}
        (bundle / "set.json").write_bytes(encoded(changed(planted, change)))
        if whole_set:
            assert len(check(bundle)) == 64
        else:
            assert _refusal(bundle) == "invalid_value"


def test_a_key_of_other_cases_is_refused(whole: Sealed, tmp_path: Path) -> None:
    """Refuse a key that fits the digest in the set and names other cases, or too few recipes."""
    planted, key = (json.loads(path.read_bytes()) for path in (whole.planted, whole.key))
    few = [one for one in key["cases"] if not one["recipe"].startswith("sound-")]
    for cases, listed, code in (
        ([*key["cases"][1:]], planted["cases"], "cases_differ"),
        (few, [one["sha256"] for one in few], "too_few_recipes"),
    ):
        other = {**key, "cases": cases}
        digest = sha256(canonical_bytes(other)).hexdigest()
        paths = (tmp_path / "set.json", tmp_path / "key.json", tmp_path / "answers.json")
        documents = (
            {**planted, "cases": listed, "commitment_sha256": digest},
            other,
            whole.answers(),
        )
        for path, document in zip(paths, documents, strict=True):
            path.write_bytes(encoded(document))
        with pytest.raises(DocumentError) as refused:
            score(*paths)
        assert refused.value.code == code


def test_the_layout_of_a_document_does_not_matter(whole: Sealed, tmp_path: Path) -> None:
    """Score the same set and key in another layout, and get the same digests."""
    paths = (tmp_path / "set.json", tmp_path / "key.json")
    for path, original in zip(paths, (whole.planted, whole.key), strict=True):
        path.write_bytes(encoded(json.loads(original.read_bytes())))
    answers = tmp_path / "answers.json"
    answers.write_bytes(encoded(whole.answers()))
    assert score(*paths, answers) == score(whole.planted, whole.key, answers)


def test_nothing_is_written_when_the_files_are_refused(tmp_path: Path) -> None:
    """Refuse equal bytes, a file and a set that are too large, and a file that is not there."""
    path, files = written(tmp_path, draft())
    new = tmp_path / "new"
    names = [entry["file"] for entry in draft()["files"]]

    def refused() -> str:
        with pytest.raises(DocumentError) as error:
            seal(path, files, new)
        assert not new.exists()
        return error.value.code

    (files / names[1]).write_bytes((files / names[0]).read_bytes())
    assert refused() == "duplicate_case"
    for at, name in enumerate(names[:5]):  # together four times sixteen MiB and one byte
        with (files / name).open("wb") as grown:
            grown.write(bytes([at + 1]))
            grown.truncate(16 * MIB if at < 4 else 1)
    assert refused() == "document_too_large"
    (files / names[4]).unlink()
    with pytest.raises(FileNotFoundError):
        seal(path, files, new)
    assert not new.exists() and 4 * 16 * MIB == MAX_CASE_BYTES
    with (files / names[0]).open("wb") as grown:
        grown.truncate(16 * MIB + 1)
    assert refused() == "document_too_large"


def test_a_folder_is_used_once(tmp_path: Path) -> None:
    """Leave a folder alone that is there already, whatever it holds."""
    challenge = sealed(tmp_path)
    before = {path: path.read_bytes() for path in challenge.folder.rglob("*") if path.is_file()}
    with pytest.raises(DocumentError) as refused:
        seal(tmp_path / "draft.json", tmp_path / "files", challenge.folder)
    assert refused.value.code == "already_there"
    assert before == {
        path: path.read_bytes() for path in challenge.folder.rglob("*") if path.is_file()
    }
