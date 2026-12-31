# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — tests of the challenge command
"""Run the challenge command over real folders: its reports, its exit codes and its refusals."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from challenge_documents import Sealed, draft, encoded, sealed, written
from probantia_experiments.challenge import main, score
from probantia_experiments.command import main as command

INVALID = {"code": "invalid_arguments", "status": "invalid_invocation"}


def run(*arguments: object) -> tuple[int, Any]:
    """Return the exit code and the report of the command, which is one line."""
    output = io.StringIO()
    code = main([str(argument) for argument in arguments], output=output)
    assert output.getvalue().endswith("}\n") and output.getvalue().count("\n") == 1
    return code, json.loads(output.getvalue())


@pytest.fixture(scope="module")
def whole(tmp_path_factory: pytest.TempPathFactory) -> Sealed:
    """Seal the synthetic challenge once, with right answers beside it."""
    challenge = sealed(tmp_path_factory.mktemp("challenge"))
    _answers(challenge).write_bytes(encoded(challenge.answers()))
    return challenge


def _answers(challenge: Sealed) -> Path:
    return challenge.folder.parent / "answers.json"


def test_the_three_words_follow_each_other(tmp_path: Path) -> None:
    """Seal, check what was handed over and score the answers, by the whole command."""
    path, files = written(tmp_path, draft())
    output = io.StringIO()
    words = ["challenge", "seal", str(path), str(files), str(tmp_path / "new")]
    assert command(words, output=output) == 0
    stated = json.loads(output.getvalue())
    planted = tmp_path / "new/bundle/set.json"
    assert stated == {
        "status": "sealed",
        "name": "synthetic-challenge",
        "cases": 22,
        "set_sha256": sha256(planted.read_bytes()).hexdigest(),
        "commitment_sha256": sha256((tmp_path / "new/key.json").read_bytes()).hexdigest(),
    }
    assert run("check", tmp_path / "new/bundle") == (0, {**stated, "status": "complete"})


def test_a_score_is_printed_whatever_its_outcome_is(whole: Sealed, tmp_path: Path) -> None:
    """Exit with zero for a check that held and for one that failed."""
    paths = [whole.planted, whole.key, _answers(whole)]
    assert run("score", *paths) == (0, score(*paths))
    wrong = tmp_path / "wrong.json"
    names = {recipe: "accepted" for recipe in whole.recipes.values()}
    wrong.write_bytes(encoded(whole.answers(names)))
    code, found = run("score", *paths[:2], wrong)
    assert (code, found["outcome"]) == (0, "failed")


def test_a_refusal_names_the_file_of_the_usage(whole: Sealed, tmp_path: Path) -> None:
    """Give every file the name that the usage has for it."""
    broken = tmp_path / "broken.json"
    broken.write_bytes(b"[]")
    sound, files = written(tmp_path, draft())
    good = [whole.planted, whole.key, _answers(whole)]
    calls: list[tuple[tuple[object, ...], str, str]] = [
        (("seal", broken, files, tmp_path / "new"), "DRAFT", "wrong_type"),
        (("seal", sound, files, whole.folder), "NEW_FOLDER", "already_there"),
        (("score", broken, *good[1:]), "SET", "wrong_type"),
        (("score", good[0], broken, good[2]), "KEY", "wrong_type"),
        (("score", *good[:2], broken), "ANSWERS", "wrong_type"),
    ]
    (tmp_path / "bundle").mkdir()
    (tmp_path / "bundle/set.json").write_bytes(b"[]")
    calls.append((("check", tmp_path / "bundle"), "BUNDLE", "wrong_type"))
    twice = tmp_path / "twice"
    twice.mkdir()
    for entry in draft()["files"]:
        (twice / entry["file"]).write_text("the same", encoding="utf-8")
    calls.append((("seal", sound, twice, tmp_path / "new"), "FILES", "duplicate_case"))
    for arguments, file, reason in calls:
        code, found = run(*arguments)
        assert (code, found["status"], found["file"], found["code"]) == (2, "refused", file, reason)
        assert set(found) == {"status", "code", "detail", "file"}


def test_what_cannot_be_read_or_written_is_unavailable(whole: Sealed, tmp_path: Path) -> None:
    """Exit with three for a missing file, and for a folder whose parent is missing."""
    absent = tmp_path / "absent"
    sound, files = written(tmp_path, draft())
    good = [whole.planted, whole.key, _answers(whole)]
    calls: list[tuple[tuple[object, ...], str]] = [
        (("seal", absent, files, tmp_path / "new"), "DRAFT"),
        (("seal", sound, absent, tmp_path / "new"), "FILES"),
        (("seal", sound, files, absent / "new"), "NEW_FOLDER"),
        (("check", absent), "BUNDLE"),
        (("score", absent, *good[1:]), "SET"),
        (("score", good[0], absent, good[2]), "KEY"),
        (("score", *good[:2], absent), "ANSWERS"),
    ]
    for arguments, file in calls:
        unavailable = {"status": "unavailable", "code": "file_unavailable", "file": file}
        assert run(*arguments) == (3, unavailable)
    assert not (tmp_path / "new").exists()


@pytest.mark.parametrize(
    "words",
    [[], ["seal"], ["seal", "a", "b"], ["seal", *"abcd"], ["check"], ["check", "a", "b"]]
    + [["score", "a", "b"], ["score", *"abcd"], ["open", "a"], ["SEAL", "a", "b", "c"]],
)
def test_other_words_are_no_invocation(words: list[str]) -> None:
    """Exit with four for a word that is unknown and for too many or too few paths."""
    assert run(*words) == (4, INVALID)


@pytest.mark.parametrize(
    "words", [["--help"], ["-h"], ["seal", "--help"], ["check", "-h"], ["score", "--help"]]
)
def test_the_usage_is_printed(words: list[str]) -> None:
    """Print the usage alone and after a word."""
    output = io.StringIO()
    assert main(words, output=output) == 0
    assert output.getvalue().startswith("usage: probantia-experiments challenge seal DRAFT")


def test_a_program_of_its_own_reads_its_arguments_and_prints(whole: Sealed) -> None:
    """Take the words of the process and write to its output when a caller gives neither."""
    program = "import sys; from probantia_experiments.challenge import main; sys.exit(main())"
    bundle = str(whole.folder / "bundle")
    ended = subprocess.run(
        [sys.executable, "-c", program, "check", bundle],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))},
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert (ended.returncode, ended.stderr) == (0, "")
    assert json.loads(ended.stdout) == run("check", bundle)[1]
