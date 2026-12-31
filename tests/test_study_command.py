# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — command of a study with a frozen plan
"""Ask a study through the command, with real files and folders."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from collections.abc import Iterator
from hashlib import sha256
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from probantia_admission.adapter import bundle_at

from improvement_documents import Change, changed, encode
from probantia_experiments.command import main as command
from probantia_experiments.study import ImprovementStudy, main, scorer_sha256
from study_documents import DEPARTURES, EARLIER, RESULTS, plan

INVALID = {"code": "invalid_arguments", "status": "invalid_invocation"}


def run(*arguments: object) -> tuple[int, Any]:
    """Return the exit code and the report of the command, which is one line."""
    output = io.StringIO()
    code = main([str(argument) for argument in arguments], output=output)
    assert output.getvalue().endswith("}\n") and output.getvalue().count("\n") == 1
    return code, json.loads(output.getvalue())


def results(folder: Path, document: Any = RESULTS) -> Path:
    """Write results into a folder of their own."""
    folder.mkdir()
    (folder / "cohort.json").write_bytes(encode(document))
    return folder


def frozen(folder: Path) -> Path:
    """Freeze the synthetic plan in a file, with the digest that the command states."""
    _, stated = run("scorer")
    path = folder / "plan.json"
    path.write_bytes(encode(plan(stated["scorer_sha256"])))
    return path


@pytest.fixture
def unreadable(tmp_path: Path) -> Iterator[Path]:
    """Write results whose cohort nobody may read."""
    folder = results(tmp_path / "unreadable")
    (folder / "cohort.json").chmod(0)
    yield folder
    (folder / "cohort.json").chmod(0o600)


def test_the_scorer_states_its_digest() -> None:
    """Print what a plan has to name."""
    assert run("scorer") == (0, {"status": "stated", "scorer_sha256": scorer_sha256()})


@pytest.mark.parametrize("group", ["study", "boundary"])
def test_the_scorer_writes_the_document_with_its_digest(group: str, tmp_path: Path) -> None:
    """Name every source file of the package, and never replace a file."""
    path = tmp_path / "scorer.json"
    output = io.StringIO()
    assert command([group, "scorer", str(path)], output=output) == 0
    assert json.loads(output.getvalue()) == {"status": "stated", "scorer_sha256": scorer_sha256()}
    data = path.read_bytes()
    assert sha256(data).hexdigest() == scorer_sha256()
    named = json.loads(data)
    source = resources.files("probantia_experiments").joinpath("study.py").read_bytes()
    assert named["study.py"] == sha256(source).hexdigest()
    assert "common/harness.py" in named
    unavailable = {"code": "file_unavailable", "file": "FILE", "status": "unavailable"}
    for taken in (path, tmp_path / "absent" / "scorer.json"):
        output = io.StringIO()
        assert command([group, "scorer", str(taken)], output=output) == 3
        assert json.loads(output.getvalue()) == unavailable
    assert path.read_bytes() == data


def test_a_program_of_its_own_reads_its_arguments_and_prints() -> None:
    """Take the words of the process and write to its output when a caller gives neither."""
    program = "import sys; from probantia_experiments.study import main; sys.exit(main())"
    ended = subprocess.run(
        [sys.executable, "-c", program, "scorer"],
        env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, sys.path))},
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    assert (ended.returncode, ended.stderr) == (0, "")
    assert json.loads(ended.stdout) == run("scorer")[1]


def test_a_plan_is_declared(tmp_path: Path) -> None:
    """Print the declaration of the study, whose last freeze is the file of the plan."""
    path = frozen(tmp_path)
    code, stated = run("declare", path)
    assert (code, stated["status"], set(stated)) == (0, "declared", {"status", "declaration"})
    declaration = stated["declaration"]
    assert declaration["schema_id"] == "probantia_admission.adapter_protocol.v1"
    assert declaration["document_kind"] == "declaration"
    assert declaration["freeze_sha256s"] == [EARLIER, sha256(path.read_bytes()).hexdigest()]
    assert declaration["units"][0] == {"name": "epoch-1/block-1", "parent": "epoch-1"}
    assert len(declaration["units"]) == 11


def test_a_plan_of_another_scorer_is_refused(tmp_path: Path) -> None:
    """Stop at the plan when another release would judge the results."""
    path = tmp_path / "plan.json"
    path.write_bytes(encode(plan("0" * 64)))
    refused = {
        "status": "refused",
        "code": "another_scorer",
        "detail": "the plan was frozen with another scorer",
        "file": "PLAN",
    }
    for arguments in (("declare", path), ("ask", path, "x"), ("compare", path, "x", "y")):
        assert run(*arguments) == (2, refused)


def test_results_are_asked_about(tmp_path: Path) -> None:
    """Print the state of every block and the outcome, or the ground of the refusal."""
    path, folder = frozen(tmp_path), results(tmp_path / "one")
    code, stated = run("ask", path, folder)
    study = ImprovementStudy(path.read_bytes())
    inspection = study.inspect(bundle_at(folder))
    assert (code, stated["status"]) == (0, "accepted")
    assert set(stated) == {"status", "inspection", "outcome"}
    assert stated["inspection"]["units"] == [
        {"unit": one.unit, "state": one.state, "reason": one.reason} for one in inspection.units
    ]
    assert stated["inspection"]["ground"] is None
    outcome = stated["outcome"]
    assert (outcome["word"], outcome["scored_zero"]) == ("practically_established", 1)
    departed = results(tmp_path / "two", changed(RESULTS, DEPARTURES["another_rule"][0]))
    code, stated = run("ask", path, departed)
    assert (code, stated["status"], stated["outcome"]) == (5, "refused", None)
    assert (stated["inspection"]["ground"], stated["inspection"]["units"]) == ("another_rule", [])


def test_results_are_compared(tmp_path: Path) -> None:
    """Exit with zero only when the second results agree with the first."""
    path, first, second = frozen(tmp_path), results(tmp_path / "1"), results(tmp_path / "2")
    code, stated = run("compare", path, first, second)
    assert (code, stated["status"], set(stated)) == (0, "agrees", {"status", "comparison"})
    assert stated["comparison"]["deciding"] == stated["comparison"]["reported"] == []
    reason: Change = {("epochs", 0, "blocks", 0, "excluded_for"): "no_forecast"}
    third = results(tmp_path / "3", changed(RESULTS, reason))
    code, stated = run("compare", path, first, third)
    assert (code, stated["status"]) == (5, "differs")
    assert stated["comparison"]["result"] == "differs"
    before_and_after = "excluded (warming_up) and abstained (no_forecast)"
    assert stated["comparison"]["deciding"] == [f"epoch-1/block-1: {before_and_after}"]
    fourth = results(tmp_path / "4", changed(RESULTS, DEPARTURES["another_rule"][0]))
    code, stated = run("compare", path, first, fourth)
    assert (code, stated["status"]) == (5, "undecided")


def test_a_folder_that_cannot_be_read_is_named(tmp_path: Path, unreadable: Path) -> None:
    """Report which of the arguments no file or folder stands behind."""
    path, good, lost = frozen(tmp_path), results(tmp_path / "good"), tmp_path / "lost"
    unavailable = {"status": "unavailable", "code": "file_unavailable"}
    for arguments, name in (
        (("declare", lost), "PLAN"),
        (("ask", path, lost), "FOLDER"),
        (("ask", path, good / "cohort.json"), "FOLDER"),
        (("ask", path, unreadable), "FOLDER"),
        (("compare", path, lost, good), "FIRST"),
        (("compare", path, good, lost), "SECOND"),
        (("compare", path, good, unreadable), "FIRST or SECOND"),
        (("compare", path, unreadable, good), "FIRST or SECOND"),
    ):
        assert run(*arguments) == (3, {**unavailable, "file": name}), arguments


def test_a_folder_with_more_than_files_is_refused(tmp_path: Path) -> None:
    """Refuse a link, which may lead to a file that changes, and name the folder that holds it."""
    path, good, linked = frozen(tmp_path), results(tmp_path / "good"), tmp_path / "linked"
    linked.mkdir()
    (linked / "cohort.json").symlink_to(good / "cohort.json")
    refused = {
        "status": "refused",
        "code": "not_regular_file",
        "detail": "the bundle holds more than regular files",
    }
    assert run("ask", path, linked) == (2, {**refused, "file": "FOLDER"})
    assert run("compare", path, linked, good) == (2, {**refused, "file": "FIRST"})
    assert run("compare", path, good, linked) == (2, {**refused, "file": "SECOND"})


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["scorer", "x", "y"],
        ["declare"],
        ["declare", "x", "y"],
        ["ask", "x"],
        ["ask", "x", "y", "z"],
        ["compare", "x", "y"],
        ["compare", "x", "y", "z", "w"],
        ["Scorer"],
        ["ask", "x", "--help", "y"],
    ],
)
def test_other_arguments_are_refused(arguments: list[str]) -> None:
    """Refuse a call that the usage does not know, before any file is read."""
    assert run(*arguments) == (4, INVALID)


@pytest.mark.parametrize("option", ["--help", "-h"])
def test_the_usage_names_every_form(option: str) -> None:
    """Print one usage of the group, alone and after each word."""
    texts = set()
    for words in ([], ["scorer"], ["declare"], ["ask"], ["compare"]):
        output = io.StringIO()
        assert command(["study", *words, option], output=output) == 0
        texts.add(output.getvalue())
    (usage,) = texts
    for form in ("scorer [FILE]", "declare PLAN", "ask PLAN FOLDER", "compare PLAN FIRST SECOND"):
        assert f"probantia-experiments study {form}\n" in usage
