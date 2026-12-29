# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — command and check of the improvement score
"""Score and verify through the command, with real files, and refuse every altered score."""

from __future__ import annotations

import io
import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

import probantia_experiments
from improvement_documents import SOUND, Change, changed, encode, of_values
from probantia_experiments.command import main as command
from probantia_experiments.improvement import Difference, DifferenceCode, differences, main, score
from probantia_experiments.refusal import DocumentError

#: A cohort that is established although every interval is too wide.
WIDE = of_values("2", "5", "3", "4")
INVALID = {"code": "invalid_arguments", "status": "invalid_invocation"}


def run(*arguments: object) -> tuple[int, Any]:
    """Return the exit code and the report of the command, which is one line."""
    output = io.StringIO()
    code = main([str(argument) for argument in arguments], output=output)
    assert output.getvalue().endswith("}\n") and output.getvalue().count("\n") == 1
    return code, json.loads(output.getvalue())


def written(folder: Path, document: Any, name: str = "cohort.json") -> Path:
    """Write a document into a file of its own."""
    path = folder / name
    path.write_bytes(encode(document))
    return path


def record_of(folder: Path, document: Any) -> tuple[Path, Any]:
    """Return the file of a cohort and its score as the command prints it."""
    path = written(folder, document)
    code, record = run("score", path)
    assert code == 0
    return path, record


@pytest.mark.parametrize("document", [SOUND, WIDE, of_values(), of_values("1", complete=False)])
def test_a_score_is_printed_and_confirmed(tmp_path: Path, document: Any) -> None:
    """Print the score of the function with its environment, and confirm it from the file."""
    path, record = record_of(tmp_path, document)
    environment = record.pop("numeric_environment")
    assert set(environment) == {"implementation", "machine", "python"}
    assert environment["python"].startswith(f"{sys.version_info[0]}.{sys.version_info[1]}.")
    assert record.pop("schema_id") == "probantia_experiments.improvement_score.v1"
    assert record.pop("status") == "scored"
    assert record == score(encode(document))
    stored = tmp_path / "score.json"
    with stored.open("w", encoding="utf-8") as output:
        assert command(["improvement", "score", str(path)], output=output) == 0
    assert run("verify", stored, path) == (
        0,
        {"status": "confirmed", "primary_sha256": record["primary_sha256"], "differences": []},
    )


def test_another_layout_of_the_documents_changes_nothing(tmp_path: Path) -> None:
    """Take the same cohort with other spaces and another order of its members."""
    _, record = record_of(tmp_path, SOUND)
    turned = json.dumps(dict(reversed(SOUND.items())), indent=4).encode()
    assert score(turned) == score(encode(SOUND))
    assert differences(json.dumps(record, indent=1).encode(), turned) == ()


LOWER = ("primary", "components", "last_value", "relations", "lower_bound_to_margin")
BINDING = ("secondary", "epoch_bootstrap", "primary_sha256")
SWAPPED = [
    "incomplete_enrolment",
    "insufficient_support",
    "insufficient_precision",
    "practically_established",
    "detected_below_margin",
    "not_detected",
]
#: Every way to alter a score, with the place that the check names and what it means.
ALTERED: list[tuple[Change, DifferenceCode, str]] = [
    ({("schema_id",): "other"}, "invalid_value", "schema_id"),
    ({("status",): "described"}, "invalid_value", "status"),
    ({("primary",): None}, "invalid_value", "primary"),
    ({("primary", "estimand"): "pooled_samples"}, "invalid_value", "primary.estimand"),
    ({("primary", "component_rule"): "any"}, "invalid_value", "primary.component_rule"),
    (
        {("primary", "components", "trend", "relations"): ...},
        "missing_field",
        "primary.components.trend.relations",
    ),
    ({("primary", "outcome"): ...}, "missing_field", "primary.outcome"),
    ({("primary", "further"): 1}, "unexpected_field", "primary"),
    ({("further",): 1}, "unexpected_field", ""),
    ({("primary", "precedence"): SWAPPED}, "precedence_not_exact", "primary.precedence"),
    (
        {("primary", "components", "last_value"): ...},
        "alternative_set_incomplete",
        "primary.components.last_value",
    ),
    ({("primary", "components"): None}, "alternative_set_incomplete", "primary.components"),
    ({("primary", "inference", "k"): 8}, "inference_unit_not_epoch", "primary.inference.k"),
    (
        {("primary", "inference", "unit"): "block"},
        "inference_unit_not_epoch",
        "primary.inference.unit",
    ),
    (
        {("primary", "counts", "blocks_included"): 9},
        "counts_inconsistent",
        "primary.counts.blocks_included",
    ),
    (
        {("primary", "excluded", "blocks"): [{"block_id": "block-1"}]},
        "exclusions_inconsistent",
        "primary.excluded.blocks",
    ),
    ({LOWER: "within"}, "relation_inconsistent", ".".join(LOWER)),
    (
        {("primary", "components", "last_value", "mean"): "3.51"},
        "component_inconsistent",
        "primary.components.last_value.mean",
    ),
    (
        {("primary", "components", "last_value", "display", "width"): "0.5"},
        "component_inconsistent",
        "primary.components.last_value.display.width",
    ),
    (
        {("primary", "conditions", "failed_precision"): False},
        "conditions_inconsistent",
        "primary.conditions.failed_precision",
    ),
    # A number is no truth value, although Python calls the two equal.
    (
        {("primary", "conditions", "failed_precision"): 1},
        "conditions_inconsistent",
        "primary.conditions.failed_precision",
    ),
    (
        {("primary", "outcome"): "insufficient_precision"},
        "outcome_inconsistent",
        "primary.outcome",
    ),
    ({("primary", "rule", "margin"): "0.01"}, "rule_inconsistent", "primary.rule.margin"),
    ({("primary", "cohort_sha256"): "0" * 64}, "another_cohort", "primary.cohort_sha256"),
    (
        {("primary", "registration_sha256"): "0" * 64},
        "another_cohort",
        "primary.registration_sha256",
    ),
    (
        {("primary", "projection_sha256"): "0" * 64},
        "projection_digest_mismatch",
        "primary.projection_sha256",
    ),
    ({("primary_sha256",): "0" * 64}, "primary_digest_mismatch", "primary_sha256"),
    ({BINDING: "0" * 64}, "secondary_not_bound_to_primary", ".".join(BINDING)),
    (
        {("secondary", "pooled_samples", "projection_sha256"): None},
        "secondary_not_bound_to_primary",
        "secondary.pooled_samples.projection_sha256",
    ),
    (
        {("secondary", "epoch_bootstrap", "seed"): 1},
        "secondary_inconsistent",
        "secondary.epoch_bootstrap.seed",
    ),
    ({("secondary", "pooled_samples"): ...}, "missing_field", "secondary.pooled_samples"),
    ({("numeric_environment",): None}, "invalid_environment", "numeric_environment"),
    (
        {("numeric_environment", "python"): "3.13\n"},
        "invalid_environment",
        "numeric_environment.python",
    ),
    (
        {("numeric_environment", "machine"): "x" * 65},
        "invalid_environment",
        "numeric_environment.machine",
    ),
    (
        {("numeric_environment", "machine"): 64},
        "invalid_environment",
        "numeric_environment.machine",
    ),
    ({("numeric_environment", "machine"): ...}, "missing_field", "numeric_environment.machine"),
    ({("numeric_environment", "host"): "one"}, "unexpected_field", "numeric_environment"),
]


@pytest.mark.parametrize(
    ("change", "code", "place"), ALTERED, ids=[f"{row[1]}-{row[2]}" for row in ALTERED]
)
def test_an_altered_score_is_refused_by_name(
    tmp_path: Path, change: Change, code: DifferenceCode, place: str
) -> None:
    """Name the one place that was altered and what it means there, and exit with 5."""
    path, record = record_of(tmp_path, WIDE)
    altered = changed(record, change)
    assert differences(encode(altered), encode(WIDE)) == (Difference(code, place),)
    stored = written(tmp_path, altered, "score.json")
    assert run("verify", stored, path) == (
        5,
        {
            "status": "differs",
            "primary_sha256": record["primary_sha256"],
            "differences": [{"code": code, "place": place}],
        },
    )


def test_every_difference_is_reported(tmp_path: Path) -> None:
    """Return all places in the order of the record, also for the score of another cohort."""
    path, record = record_of(tmp_path, WIDE)
    altered = changed(
        record, {("primary", "outcome"): "not_detected", BINDING: "x", ("status",): "done"}
    )
    _, report = run("verify", written(tmp_path, altered, "score.json"), path)
    assert [one["place"] for one in report["differences"]] == [
        "status",
        "primary.outcome",
        ".".join(BINDING),
    ]
    codes = {one.code for one in differences(encode(record), encode(SOUND))}
    assert {"another_cohort", "counts_inconsistent", "component_inconsistent"} <= codes
    assert "rule_inconsistent" not in codes


@pytest.mark.parametrize("document", [[], "scored", None, 5])
def test_a_document_that_is_no_score_differs_as_a_whole(document: Any) -> None:
    """Report one difference without a place."""
    assert differences(encode(document), encode(WIDE)) == (Difference("invalid_value", ""),)


def test_the_environment_may_be_any(tmp_path: Path) -> None:
    """Confirm a score that another interpreter on another machine computed."""
    path, record = record_of(tmp_path, SOUND)
    elsewhere = {"implementation": "", "machine": "riscv64", "python": "3.99.0rc1+ local"}
    assert elsewhere.keys() == record["numeric_environment"].keys()
    record["numeric_environment"] = elsewhere
    assert run("verify", written(tmp_path, record, "score.json"), path)[0] == 0


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["score"],
        ["verify"],
        ["check"],
        ["check", "a"],
        ["verify", "a"],
        ["score", "a", "b"],
        ["check", "a", "b"],
        ["verify", "a", "b", "c"],
        ["score", "a", "--help"],
        ["Score", "a"],
    ],
)
def test_other_arguments_are_an_invalid_invocation(arguments: list[str]) -> None:
    """Exit with 4 before any file is opened."""
    assert run(*arguments) == (4, INVALID)


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_help_is_printed_alone_and_after_each_word(flag: str) -> None:
    """Print one usage that names both forms."""
    texts = set()
    for arguments in ([flag], ["score", flag], ["verify", flag]):
        output = io.StringIO()
        assert main(arguments, output=output) == 0
        texts.add(output.getvalue())
    (usage,) = texts
    assert usage.startswith("usage: probantia-experiments improvement score COHORT\n")
    assert " improvement verify SCORE COHORT\n" in usage


def test_the_report_names_the_file_that_stops_it(tmp_path: Path) -> None:
    """Tell the score from the cohort, a refusal from a file that is not there."""
    path, record = record_of(tmp_path, SOUND)
    stored, broken = written(tmp_path, record, "score.json"), tmp_path / "broken.json"
    broken.write_bytes(b"{")
    refusal = {
        "status": "refused",
        "code": "not_json",
        "detail": "the document is not one JSON value",
    }
    assert run("score", broken) == (2, {**refusal, "file": "COHORT"})
    assert run("verify", stored, broken) == (2, {**refusal, "file": "COHORT"})
    assert run("verify", broken, path) == (2, {**refusal, "file": "SCORE"})
    missing = {"status": "unavailable", "code": "file_unavailable"}
    assert run("score", tmp_path / "none") == (3, {**missing, "file": "COHORT"})
    assert run("verify", stored, tmp_path / "none") == (3, {**missing, "file": "COHORT"})
    assert run("verify", tmp_path / "none", path) == (3, {**missing, "file": "SCORE"})


def test_only_a_regular_file_with_one_name_is_read(tmp_path: Path) -> None:
    """Refuse a link, a folder, a pipe, a socket and a second name, and follow a linked folder."""
    path = written(tmp_path, SOUND)
    (tmp_path / "link").symlink_to(path)
    os.mkfifo(tmp_path / "pipe")
    with socket.socket(socket.AF_UNIX) as server:
        before = Path.cwd()
        os.chdir(tmp_path)  # the address of a socket holds only a short path
        try:
            server.bind("socket")
        finally:
            os.chdir(before)
    for name in ("link", "pipe", "socket", "."):
        code, report = run("score", tmp_path / name)
        assert (code, report["code"]) == (2, "not_regular_file"), name
        found = "a symbolic link" if name == "link" else "no regular file"
        assert report["detail"] == f"the path is {found}", name
    (tmp_path / "folder").symlink_to(tmp_path, target_is_directory=True)
    assert run("score", tmp_path / "folder" / "cohort.json")[0] == 0
    (tmp_path / "second.json").hardlink_to(path)
    code, report = run("score", path)
    assert (code, report["code"]) == (2, "not_single_link")


def test_folders_that_link_in_a_circle_are_unavailable(tmp_path: Path) -> None:
    """Tell a path that leads nowhere from a path that is itself a link."""
    (tmp_path / "one").symlink_to(tmp_path / "two")
    (tmp_path / "two").symlink_to(tmp_path / "one")
    assert run("score", tmp_path / "one" / "cohort.json")[0] == 3
    code, report = run("score", tmp_path / "one")
    assert (code, report["code"]) == (2, "not_regular_file")


def test_a_file_that_is_too_long_is_refused(tmp_path: Path) -> None:
    """Read one byte more than a document may have and refuse it."""
    path = tmp_path / "cohort.json"
    limit = 16 * 1024 * 1024
    document = encode(SOUND)
    path.write_bytes(document + b" " * (limit - len(document)))
    assert run("score", path)[0] == 0
    path.write_bytes(document + b" " * (limit - len(document) + 1))
    code, report = run("score", path)
    assert (code, report["code"]) == (2, "document_too_large")


def test_a_failing_destination_is_unavailable(tmp_path: Path) -> None:
    """Return 3 or higher when the report cannot be written."""
    path, record = record_of(tmp_path, SOUND)
    altered = written(tmp_path, changed(record, {("status",): "no"}), "altered.json")
    closed = io.StringIO()
    closed.close()
    assert main(["--help"], output=closed) == 3
    assert main(["score", str(path)], output=closed) == 3
    assert main(["verify", str(altered), str(path)], output=closed) == 5
    assert main([], output=closed) == 4


def test_the_function_refuses_what_the_command_refuses() -> None:
    """Raise the refusal of either document to a caller."""
    for record, cohort, code in ((b"{", SOUND, "not_json"), (b"{}", [], "wrong_type")):
        with pytest.raises(DocumentError) as refused:
            differences(record, encode(cohort))
        assert refused.value.code == code


def test_the_main_function_takes_the_arguments_and_the_output_of_its_process() -> None:
    """Call it in a real process without an argument, as the console script does."""
    called = subprocess.run(
        [
            sys.executable,
            "-c",
            "import probantia_experiments.improvement as m; raise SystemExit(m.main())",
            "-h",
        ],
        env={**os.environ, "PYTHONPATH": str(Path(probantia_experiments.__file__).parents[1])},
        capture_output=True,
        text=True,
        check=False,
    )
    assert (called.returncode, called.stderr) == (0, "")
    assert called.stdout.startswith("usage: ")
