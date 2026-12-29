# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — isolated steps
"""Start real programs in the way a launcher does, and compare what it is told."""

from __future__ import annotations

import os
import signal
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from frame_documents import seal
from harness_process import children, isolating_process, measure_children, wait_until
from probantia_experiments.common.custody import commit_secret, release_secret
from probantia_experiments.common.launch import StartedStep, start
from probantia_experiments.common.refusal import HarnessRefusal


@pytest.fixture(autouse=True)
def _measured(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in measure_children(tmp_path_factory.mktemp("coverage")).items():
        monkeypatch.setenv(name, value)


def launch(place: Path, code: str, **changes: Any) -> StartedStep:
    """Start Python code under a valid frame, with some of the values changed."""
    frame, pin = seal(place)
    values: dict[str, Any] = {
        "frame": frame,
        "frame_sha256": pin,
        "command": (sys.executable, "-I", "-c", code),
        "folder": place,
        "seconds": 120,
        "output_bytes": 1 << 20,
        "environment": {},
        "release": None,
    }
    values |= changes
    return start(values.pop("frame"), values.pop("frame_sha256"), values.pop("command"), **values)


def test_a_started_step_reports_its_end_and_what_it_wrote(tmp_path: Path) -> None:
    """Hand over the folder and the variables, and return the code and both outputs."""
    work = tmp_path / "work"
    work.mkdir()
    code = (
        "import os, sys; print(os.getcwd(), sorted(set(os.environ) - {'LC_CTYPE'})); "
        "print(os.environ['TONE'], file=sys.stderr); sys.exit(3)"
    )
    told = launch(tmp_path, code, folder=work, environment={"TONE": "a"})
    assert told == StartedStep("exited", 3, f"{work} ['TONE']\n".encode(), b"a\n")


@pytest.mark.parametrize(
    ("code", "bounds", "expected"),
    [
        ("import os; os.kill(os.getpid(), 9)", {}, ("signalled", 9, b"")),
        ("import time; time.sleep(100000)", {"seconds": 1}, ("time_limit", None, b"")),
        ("print('x' * 100000)", {"output_bytes": 10}, ("output_limit", None, b"x" * 10)),
    ],
)
def test_the_other_endings_and_the_bounds_are_those_of_the_harness(
    tmp_path: Path, code: str, bounds: dict[str, int], expected: tuple[str, int | None, bytes]
) -> None:
    """Report a signal and each bound, and never mistake one bound for the other."""
    told = launch(tmp_path, code, **bounds)
    assert (told.ending, told.code, told.stdout, told.stderr) == (*expected, b"")


def test_the_release_of_the_order_opens_the_randomness(tmp_path: Path) -> None:
    """Start a frame with randomness with its release only."""
    commitment = commit_secret(tmp_path / "custody", experiment="tones", custodian="mira")
    declared = {"commitment_sha256": commitment.sha256, "custodian": commitment.custodian}
    frame, pin = seal(tmp_path, "random.json", randomness=declared)
    with pytest.raises(HarnessRefusal) as refused:
        launch(tmp_path, "print(1)", frame=frame, frame_sha256=pin)
    assert refused.value.code == "release_missing"
    release = release_secret(tmp_path / "custody", frame, pin)
    told = launch(tmp_path, "print(1)", frame=frame, frame_sha256=pin, release=release)
    assert (told.ending, told.code, told.stdout) == ("exited", 0, b"1\n")


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"frame_sha256": "0" * 64}, "frame_not_pinned"),
        ({"seconds": 7 * 24 * 3600 + 1}, "limits_invalid"),
        ({"output_bytes": (256 << 20) + 1}, "limits_invalid"),
        ({"command": ("python3",)}, "command_invalid"),
    ],
)
def test_a_refusal_before_the_start_keeps_its_code_and_its_detail(
    tmp_path: Path, change: dict[str, Any], code: str
) -> None:
    """Say with a code and a sentence, both text, that nothing was started."""
    with pytest.raises(HarnessRefusal) as refused:
        launch(tmp_path, "open('started', 'w')", **change)
    assert refused.value.code == code
    assert isinstance(refused.value.detail, str)
    assert not (tmp_path / "started").exists()


def test_an_end_that_nobody_saw_is_no_refusal(tmp_path: Path) -> None:
    """Say that the end was not observed when the isolating process was ended from outside."""
    begun = tmp_path / "begun"
    code = "import time; print('lost', flush=True); open('begun', 'w'); time.sleep(100000)"
    with ThreadPoolExecutor(1) as pool:
        running = pool.submit(launch, tmp_path, code)
        wait_until(begun.exists)
        [first] = children(isolating_process())
        os.kill(first, signal.SIGKILL)
        told = running.result(300)
    assert told == StartedStep("unobserved", None, b"", b"")
