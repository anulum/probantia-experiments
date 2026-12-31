# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — report of the timing program
"""Check that the timing program times equal work and reports where its figures come from."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from probantia_admission.adapter import bundle_at

from command_runner import run_child
from measure import (
    CPU_INFORMATION,
    EPOCHS,
    PROGRAM,
    RECIPES,
    RECORDS,
    STEPS,
    Operation,
    boundary,
    challenge,
    cohort,
    first_value,
    main,
    measure,
    operations,
    package_results,
    revision,
    summary,
)
from probantia_experiments import __version__
from probantia_experiments._strict_json import canonical_bytes
from probantia_experiments.boundary import BoundaryStudy
from probantia_experiments.challenge import score as challenge_score
from probantia_experiments.improvement import score

ROOT = Path(__file__).resolve().parents[1]
FEW = ["--warm-up", "1", "--samples", "4", "--rounds", "2"]


def test_both_implementations_do_the_same_work(tmp_path: Path) -> None:
    """Return the same value, bytes and means from both implementations of every document."""
    rows = operations(tmp_path)
    assert len(rows) == 14 * len(RECORDS) + 2
    assert {row.name for row in rows} == {
        "read",
        "write",
        "check",
        "score",
        "ask",
        "decide",
        "compare",
        "start",
    }
    assert len({(row.name, row.implementation, row.document_bytes) for row in rows}) == len(rows)
    for package, standard in zip(rows[::2], rows[1::2], strict=True):
        assert (package.name, package.document_bytes) == (standard.name, standard.document_bytes)
        assert (package.implementation, standard.implementation) == ("package", "standard library")
        assert package.call() == standard.call()
    # A question reads the plan as well as the results.
    scored = [row.document_bytes for row in rows if row.name == "score"]
    asked = [row.document_bytes for row in rows if row.name == "ask"]
    assert all(both > results for both, results in zip(asked, scored, strict=True))


def test_the_timed_cohorts_come_to_a_decision() -> None:
    """Time the whole way to the outcome, with every bound, and not a cohort without support."""
    for epochs in EPOCHS:
        primary: Any = score(canonical_bytes(cohort(epochs)))["primary"]
        assert primary["outcome"] == "practically_established"
        assert primary["inference"]["k"] == epochs


def test_the_timed_challenges_come_to_a_decision(tmp_path: Path) -> None:
    """Time the whole way to a finding, with as few recipes as can hold among them."""
    for recipes in RECIPES:
        folder = tmp_path / str(recipes)
        folder.mkdir()
        found: Any = challenge_score(*challenge(folder, recipes))
        assert (found["outcome"], found["without_defect"]["recipes"]) == ("held", recipes)


def test_the_timed_boundaries_are_supported(tmp_path: Path) -> None:
    """Time the comparison of every point, with a result that passes and one that fails."""
    for steps in STEPS:
        plan, results = boundary(tmp_path / str(steps), steps)
        study = BoundaryStudy(plan.read_bytes())
        outcome = study.outcome(bundle_at(results))
        assert outcome is not None and outcome.word == "supported"
        assert package_results(study, results) == {
            "in-1": "pass",
            "in-2": "pass",
            "out-1": "fail",
            "out-2": "fail",
        }
    (results / "rollout" / "in-1").write_bytes(b"")
    assert package_results(study, results) == {}


def test_the_timed_step_runs_to_its_end_and_every_document_is_checked(tmp_path: Path) -> None:
    """Time whole calls: a program that ends with zero, and a frame whose documents all hold."""
    assert os.access(PROGRAM[0], os.X_OK)
    rows = {(row.name, row.document_bytes): row for row in operations(tmp_path)[::2]}
    ends = [row.call() for (name, _), row in rows.items() if name == "start"]
    assert ends == [0]
    counts = [
        len(found)
        for (name, _), row in rows.items()
        if name == "check" and isinstance(found := row.call(), tuple)
    ]
    assert counts == [*RECORDS]


def test_every_call_is_made_and_only_the_kept_ones_are_timed() -> None:
    """Let the first two calls of each round return at once and every other one last a millisecond."""
    calls = 0

    def call() -> None:
        nonlocal calls
        calls += 1
        if calls % 5 not in (1, 2):
            time.sleep(0.001)

    row = measure(Operation("read", "package", 7, call), warm_up=2, samples=3, rounds=4)
    assert calls == 4 * (2 + 3)
    least = row["minimum_ns"]
    assert isinstance(least, int) and least >= 1_000_000
    assert (row["operation"], row["document_bytes"]) == ("read", 7)


def test_the_summary_of_known_samples() -> None:
    """Compute each figure of a hundred and one known samples in two rounds."""
    values = list(range(0, 1010, 10))
    assert summary([values[:51], values[51:]]) == {
        "minimum_ns": 0,
        "p50_ns": 500,
        "p95_ns": 950,
        "p99_ns": 990,
        "mean_ns": 500,
        "mean_standard_uncertainty_ns": 252.5,
        "maximum_ns": 1000,
        "calls_per_second": 2_000_000.0,
        "round_p50_ns": [250, 755],
    }


def test_the_report_names_its_origin(tmp_path: Path) -> None:
    """Write a real report with the command, the commit, the machine, the settings and every row."""
    output = tmp_path / "report.json"
    started = datetime.now(UTC).replace(microsecond=0)
    assert main(["--output", str(output), *FEW]) == 0
    report: dict[str, Any] = json.loads(output.read_text(encoding="utf-8"))
    assert {name: report[name] for name in ("commit", "modified")} == revision(ROOT)
    assert started <= datetime.fromisoformat(report["measured_at"]) <= datetime.now(UTC)
    assert report["command"] == ["benchmarks/measure.py", "--output", str(output), *FEW]
    assert report["package_version"] == __version__
    assert report["settings"] == {"warm_up": 1, "samples": 4, "rounds": 2}
    machine = report["machine"]
    assert machine["isolated"] is False
    assert machine["cpu_model"] == first_value(CPU_INFORMATION, "model name")
    assert machine["processors"] and machine["platform"] and machine["architecture"]
    assert machine["python"].startswith("CPython 3.")
    assert len(machine["load_before"]) == len(machine["load_after"]) == 3
    assert len(report["rows"]) == 14 * len(RECORDS) + 2
    for row in report["rows"]:
        order = ["minimum_ns", "p50_ns", "p95_ns", "p99_ns", "maximum_ns"]
        figures = [row[name] for name in order]
        assert figures == sorted(figures) and figures[0] > 0
        assert len(row["round_p50_ns"]) == 2
        assert 0 <= row["mean_standard_uncertainty_ns"] <= row["maximum_ns"]


@pytest.mark.parametrize("arguments", [["--samples", "1"], ["--rounds", "1"], ["--warm-up", "-1"]])
def test_counts_that_give_no_summary_are_refused(
    tmp_path: Path, arguments: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """Refuse the invocation and write no report."""
    output = tmp_path / "report.json"
    with pytest.raises(SystemExit) as stopped:
        main(["--output", str(output), *arguments])
    assert stopped.value.code == 2
    assert "at least two samples" in capsys.readouterr().err
    assert not output.exists()


def test_a_report_that_cannot_be_written_ends_with_three(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Name the reason and end with 3 for a full device and for a directory that is not there."""
    for output in (Path("/dev/full"), tmp_path / "absent/report.json"):
        with pytest.raises(SystemExit) as stopped:
            main(["--output", str(output), *FEW])
        assert stopped.value.code == 3
        assert capsys.readouterr().err.endswith(": the report cannot be written\n")


def test_a_fact_the_machine_does_not_offer_stays_absent(tmp_path: Path) -> None:
    """Return None for a missing file, an empty file and a missing field, and else the first value."""
    source = tmp_path / "cpuinfo"
    assert first_value(source) is None
    source.write_bytes(b"")
    assert first_value(source) is None
    source.write_bytes(b"processor : 0\nmodel name\t: Example 1 @ 2:1\nmodel name\t: Example 2\n")
    assert first_value(source) == "processor : 0"
    assert first_value(source, "model name") == "Example 1 @ 2:1"
    assert first_value(source, "governor") is None


def test_the_revision_follows_the_checkout(tmp_path: Path) -> None:
    """Name the commit, notice a changed tracked file and claim nothing that Git does not answer."""
    environment = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(tmp_path),
        "GIT_CONFIG_GLOBAL": "/dev/null",
    }

    def git(*arguments: str) -> str:
        code, output = run_child(
            ("/usr/bin/git", *arguments), cwd=checkout, timeout=300, environment=environment
        )
        assert code == 0
        return output.decode("utf-8").strip()

    checkout = tmp_path / "checkout"
    checkout.mkdir()
    git("init", "--quiet")
    (checkout / "file").write_bytes(b"one\n")
    git("add", "file")
    identity = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid")
    git(*identity, "commit", "--quiet", "--message", "one")
    head = git("rev-parse", "HEAD")
    assert revision(checkout) == {"commit": head, "modified": False}
    (checkout / "untracked").write_bytes(b"")
    assert revision(checkout) == {"commit": head, "modified": False}
    (checkout / "file").write_bytes(b"two\n")
    assert revision(checkout) == {"commit": head, "modified": True}
    (checkout / ".git/index").write_bytes(b"no index\n")
    assert revision(checkout) == {"commit": head, "modified": None}
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / ".git").write_bytes(b"no repository\n")
    assert revision(broken) == {"commit": None, "modified": None}
    assert revision(tmp_path / "absent") == {"commit": None, "modified": None}


def test_the_program_runs_as_a_script(tmp_path: Path) -> None:
    """Exit zero when the file itself is run, with the search path the make target gives it."""
    output = tmp_path / "report.json"
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "coverage",
            "run",
            "--parallel-mode",
            "--branch",
            "--source=benchmarks",
            "benchmarks/measure.py",
            "--output",
            str(output),
            *FEW,
        ],
        cwd=ROOT,
        env={**os.environ, "PYTHONPATH": "src:tools"},
        capture_output=True,
        check=False,
        timeout=300,
    )
    assert completed.returncode == 0, completed.stderr
    assert output.is_file()
