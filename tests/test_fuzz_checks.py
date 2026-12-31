# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — fuzzing tests
"""Run the fuzzers' checks on the documents worth keeping and hold their image to its releases."""

from __future__ import annotations

import cProfile
import json
import re
import subprocess
import sys
import zipfile
from collections.abc import Callable
from pathlib import Path
from types import CodeType

import pytest

from boundary_documents import plan as boundary_plan
from challenge_documents import draft, sealed
from check_repository_metadata import RUNTIME_DEPENDENCIES
from fuzz_checks import (
    MAX_DOCUMENT_BYTES,
    check_boundary,
    check_challenge,
    check_cohort,
    check_plan,
    check_strict_json,
    require_canonical_form,
    require_same_boundary,
    require_same_challenge,
    require_same_plan,
    require_same_score,
    write_seeds,
)
from improvement_documents import ACCEPTED, BROKEN, SOUND, changed, encode
from probantia_experiments._boundary_plan import read_boundary_plan
from probantia_experiments._document_files import parse_document
from probantia_experiments._study_plan import read_plan
from probantia_experiments.improvement import score
from scheduled_workflow_rules import FUZZ_IMAGES
from study_documents import ACCEPTED_PLANS, BROKEN_PLANS, PLANNED, PLANS_BEYOND, plan
from workflow_rules import SETUP_UV_INPUTS

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = (ROOT / ".clusterfuzzlite/Dockerfile").read_text(encoding="utf-8")
BUILD = (ROOT / ".clusterfuzzlite/build.sh").read_text(encoding="utf-8")


def _reached(check: Callable[[bytes], None], data: bytes, comparison: CodeType) -> bool:
    """Run a check and return whether it came to a comparison."""
    profile = cProfile.Profile()
    profile.runcall(check, data)
    return any(entry.code is comparison for entry in profile.getstats())


def _compared(data: bytes) -> bool:
    """Run the check and return whether it came to the comparison of the canonical form."""
    return _reached(check_strict_json, data, require_canonical_form.__code__)


@pytest.mark.parametrize(
    "data",
    [
        b'{"b":[1,-0,true,null],"a":{"":"\\u0041\\/"}}',
        # The standard library escapes this character only in its ASCII mode, the canonical form never.
        b'"\x7f"',
        '{"é":"\U0001f600","z":"\u2028"}'.encode(),
        b" [ ] ",
    ],
)
def test_accepted_documents_keep_their_canonical_form(data: bytes) -> None:
    """Accept values of every kind and come to the comparison, which the independent encoder joins for ASCII."""
    assert _compared(data)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\xff\xfe",
        b'{"a":1,"a":1}',
        b"1.5",
        b"9007199254740992",
        b'"\\ud800"',
        b"[" * 100_000,
        b"[" * 65 + b"]" * 65,
        b" " * (MAX_DOCUMENT_BYTES + 1),
    ],
)
def test_refused_documents_end_the_check(data: bytes) -> None:
    """Treat a named refusal as an answer, never as a finding, and compare nothing."""
    assert not _compared(data)


@pytest.mark.parametrize(
    ("claimed", "reason"),
    [
        (b'{"a": 1}', "does not read back as itself"),
        (b'{"a":2}', "differs from the independent encoder"),
    ],
)
def test_a_wrong_canonical_form_is_a_finding(claimed: bytes, reason: str) -> None:
    """Report bytes that are not in the canonical form, and those of another value."""
    with pytest.raises(AssertionError, match=reason):
        require_canonical_form({"a": 1}, claimed)


def test_the_image_installs_what_the_package_needs() -> None:
    """Pin each package of the run time in the lock of the image as the development lock pins it."""
    development, image = (
        (ROOT / name).read_text(encoding="utf-8")
        for name in ("requirements-dev.txt", "requirements-fuzz.txt")
    )
    for name in RUNTIME_DEPENDENCIES:
        pinned = re.findall(rf"^{name}==.*\n(?:    --hash=.*\n)+", development, re.MULTILINE)
        assert len(pinned) == 1
        assert f"\n{pinned[0]}" in image


def test_the_image_builds_with_the_selected_releases() -> None:
    """Pin both images by digest and use the uv release and the interpreter of the other workflows."""
    images = re.findall(r"^FROM (\S+)", DOCKERFILE, re.MULTILINE)
    assert len(images) == 2 and all(re.search(r"@sha256:[0-9a-f]{64}$", image) for image in images)
    assert f"/uv:{SETUP_UV_INPUTS['version']}@" in images[0]
    assert f"uv venv --python {SETUP_UV_INPUTS['python-version']} " in DOCKERFILE
    assert "--require-hashes --only-binary :all:" in DOCKERFILE
    receipt = json.loads((ROOT / "workflow-provenance.json").read_bytes())["fuzzing_images"]
    assert receipt["images"] == [
        *images,
        *(image.removeprefix("docker://") for image in FUZZ_IMAGES),
    ]


def test_a_sound_cohort_is_scored_in_both_layouts() -> None:
    """Come to the comparison for every sound document, and end before it for a refused one."""
    for change in ACCEPTED:
        data = encode(changed(SOUND, change))
        assert _reached(check_cohort, data, require_same_score.__code__), change
    for data in (b"", b"[]", encode(changed(SOUND, BROKEN[0][0]))):
        assert not _reached(check_cohort, data, require_same_score.__code__)


def test_another_score_is_a_finding() -> None:
    """Report two scores that differ in one member."""
    scored = score(encode(SOUND))
    with pytest.raises(AssertionError, match="another score"):
        require_same_score(scored, {**scored, "primary_sha256": "0" * 64})


def test_a_sound_plan_is_read_in_both_layouts() -> None:
    """Come to the comparison for every sound plan, and end before it for a refused one."""
    sound = plan("0" * 64)
    comparison = require_same_plan.__code__
    for change in ACCEPTED_PLANS:
        assert _reached(check_plan, encode(changed(sound, change)), comparison), change
    refused = [encode(changed(sound, change)) for change, _ in (BROKEN_PLANS[0], PLANS_BEYOND[0])]
    for data in (b"", b"[]", *refused):
        assert not _reached(check_plan, data, comparison)


def test_a_plan_that_says_something_else_is_a_finding() -> None:
    """Report two plans that differ in the name of one block."""
    first, second = (
        read_plan(parse_document(encode(plan("0" * 64, {**PLANNED, "epoch-1": blocks}))))
        for blocks in (("a", "b", "c"), ("a", "b", "d"))
    )
    with pytest.raises(AssertionError, match="something else"):
        require_same_plan(first, second)


def test_each_document_of_a_challenge_is_read_in_both_layouts(tmp_path: Path) -> None:
    """Come to the comparison for the four sound documents, and end before it for others."""
    challenge = sealed(tmp_path)
    documents = [draft(), challenge.answers()]
    documents += [json.loads(path.read_bytes()) for path in (challenge.planted, challenge.key)]
    comparison = require_same_challenge.__code__
    for document in documents:
        assert _reached(check_challenge, encode(document), comparison)
        assert not _reached(check_challenge, encode({**document, "more": 1}), comparison)
    for data in (b"", b"[]", encode(SOUND)):
        assert not _reached(check_challenge, data, comparison)


def test_a_challenge_that_says_something_else_is_a_finding() -> None:
    """Report two documents that differ."""
    with pytest.raises(AssertionError, match="something else"):
        require_same_challenge(("a",), ("b",))


def test_the_plan_of_a_boundary_is_read_in_both_layouts() -> None:
    """Compare a sound plan with its canonical form, and stop at one that is refused."""
    comparison = require_same_boundary.__code__
    assert _reached(check_boundary, encode(boundary_plan()), comparison)
    for data in (encode(boundary_plan(steps=0)), b"{", b"[]"):
        assert not _reached(check_boundary, data, comparison)


def test_a_boundary_that_says_something_else_is_a_finding() -> None:
    """Report two plans that differ."""
    plans = [read_boundary_plan(boundary_plan(steps=steps)) for steps in (2, 3)]
    with pytest.raises(AssertionError, match="read differently"):
        require_same_boundary(*plans)


@pytest.mark.parametrize("check", ["strict_json", "cohort", "plan", "challenge", "boundary"])
def test_the_launchers_hand_over_the_tested_checks(check: str) -> None:
    """Let the image's launchers name the checks that the tests run, and nothing else."""
    loop, _, rest = BUILD.partition("<<LAUNCHER\n")
    assert "\nfor check in strict_json cohort plan challenge boundary; do\n" in loop
    launcher = rest.partition("LAUNCHER\n")[0].replace("$check", check)
    assert f"from fuzz_checks import check_{check}\n" in launcher
    assert launcher.endswith(f"atheris.Setup(sys.argv, check_{check})\natheris.Fuzz()\n")


def test_the_engine_starts_from_sound_documents(tmp_path: Path) -> None:
    """Write every JSON file of the wheel cases once, one for every reader among them."""
    cases = ROOT / "tools/wheel_boundary_cases.json"
    archive = tmp_path / "seeds.zip"
    count = write_seeds(cases, archive)
    with zipfile.ZipFile(archive) as stored:
        documents = [stored.read(name) for name in stored.namelist()]
    assert len(set(documents)) == len(documents) == count
    compared: list[tuple[Callable[[bytes], None], Callable[..., None]]] = [
        (check_cohort, require_same_score),
        (check_plan, require_same_plan),
        (check_challenge, require_same_challenge),
        (check_boundary, require_same_boundary),
    ]
    for check, comparison in compared:
        assert any(_reached(check, document, comparison.__code__) for document in documents)


def test_the_image_writes_the_starting_documents(tmp_path: Path) -> None:
    """Run the last command of the build and find the archive under the name the engine expects."""
    command = BUILD[BUILD.index("PYTHONPATH=src:tools python") :]
    environment = {
        "OUT": str(tmp_path),
        "PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    subprocess.run(["/bin/bash", "-euc", command], cwd=ROOT, env=environment, check=True)
    for check in ("cohort", "plan", "challenge", "boundary"):
        with zipfile.ZipFile(tmp_path / f"fuzz_{check}_seed_corpus.zip") as stored:
            assert "0.json" in stored.namelist()
