# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — harness in a process of its own
"""Run the harness as a separate program, whose system calls the kernel can answer in another way.

The filter that is installed here belongs to the kernel: it refuses a call, reports a success that
never happened, or ends the process at the call. So a test meets a machine that isolates nothing, or
a crash at an exact place, without replacing anything in the package.
"""

from __future__ import annotations

import contextlib
import ctypes
import errno
import os
import signal
import struct
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import probantia_experiments
from probantia_experiments.common.custody import commit_secret, release_secret
from probantia_experiments.common.harness import Limits, run_step
from probantia_experiments.common.refusal import HarnessRefusal

ROOT = Path(__file__).resolve().parents[1]
#: By machine: the number in the audit interface and those of the calls below.
NUMBERS = {
    "x86_64": (0xC000003E, {"connect": [42], "unshare": [272], "prctl": [157], "fsync": [74], "link": [86, 265], "unlink": [87, 263], "personality": [135]}),
    "aarch64": (0xC00000B7, {"connect": [203], "unshare": [97], "prctl": [167], "fsync": [82], "link": [37], "unlink": [35], "personality": [92]}),
}  # fmt: skip
ALLOW, ANSWER, END = 0x7FFF0000, 0x00050000, 0x80000000
#: What the kernel does: the call, its first argument when only that one is meant, and the answer.
KERNELS = {
    "usual": None,
    "other-machine": None,
    # As the kernel of an ARM processor that runs no 32-bit programs, on every machine.
    "keeps-its-name": ("personality", None, ANSWER | errno.EINVAL),
    "no-namespaces": ("unshare", None, ANSWER | errno.EPERM),
    "idle-namespaces": ("unshare", None, ANSWER),
    "idle-filter": ("prctl", 22, ANSWER),
    "no-network-anywhere": ("connect", None, ANSWER | errno.ENETUNREACH),
    # The harness listens on its descriptor 3 all the time, so only the launcher connects with that one.
    "another-reason-inside": ("connect", 3, ANSWER | errno.EHOSTUNREACH),
    "ends-at-fsync": ("fsync", None, END),
    "ends-at-link": ("link", None, END),
    "ends-at-unlink": ("unlink", None, END),
}


def install(call: str, first: int | None, answer: int) -> None:
    """Answer one system call of this process and of its descendants in the given way."""
    machine, numbers = NUMBERS[os.uname().machine]
    program = [(0x20, 0, 0, 4), (0x15, 1, 0, machine), (0x06, 0, 0, ALLOW)]
    for number in numbers[call]:
        program += [(0x20, 0, 0, 0), (0x15, 0, 3, number), (0x20, 0, 0, 16)]
        program += [(0x15, 0, 1, first or 0) if first else (0x15, 0, 0, 0), (0x06, 0, 0, answer)]
    program.append((0x06, 0, 0, ALLOW))
    code = b"".join(struct.pack("=HBBI", *instruction) for instruction in program)
    held = ctypes.create_string_buffer(code, len(code))
    header = struct.pack("@HP", len(program), ctypes.addressof(held))
    system = ctypes.CDLL(None)
    zero = ctypes.c_ulong(0)
    assert system.prctl(38, ctypes.c_ulong(1), zero, zero, zero) == 0
    assert system.prctl(22, ctypes.c_ulong(2), header) == 0


def perform(action: str, *arguments: str) -> str:
    """Do what the command line asks for and return what a test compares.

    What a function of the custody returns is not printed: a test finds it in the folder.
    """
    if action == "commit":
        folder, experiment, custodian = arguments
        commit_secret(Path(folder), experiment, custodian)
        return "committed"
    if action == "release":
        folder, frame, pin = arguments
        release_secret(Path(folder), Path(frame), pin)
        return "released"
    if action == "machine":
        return os.uname().machine
    frame, pin, folder, *command = arguments
    report = run_step(Path(frame), pin, command, folder=Path(folder), limits=Limits(120, 1 << 20))
    return f"{report.ending} {report.code}"


def start(kernel: str, *arguments: object) -> subprocess.Popen[str]:
    """Start this file as a program under one of the kernels."""
    return subprocess.Popen(
        [sys.executable, __file__, kernel, *map(str, arguments)],
        env={**os.environ, "PYTHONPATH": str(Path(probantia_experiments.__file__).parents[1])},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def answer(kernel: str, *arguments: object) -> tuple[int, str]:
    """Run this file as a program and return its exit status and what it printed."""
    with start(kernel, *arguments) as process:
        stdout, stderr = process.communicate(timeout=600)
    assert stderr == ""
    return process.returncode, stdout.strip()


def wait_until(condition: Callable[[], bool]) -> None:
    """Wait for something that another process does, for minutes at most."""
    end = time.monotonic() + 300
    while not condition():
        assert time.monotonic() < end
        time.sleep(0.02)


def children(parent: int) -> list[int]:
    """Return the children of a process."""
    found = []
    for entry in Path("/proc").glob("[0-9]*/stat"):
        with contextlib.suppress(OSError):  # it ended in the meantime
            if int(entry.read_text().rpartition(")")[2].split()[1]) == parent:
                found.append(int(entry.parent.name))
    return found


def isolating_process() -> int:
    """Return the process that isolates the step of this one, which leads a session of its own.

    Another test may have left a child here too, such as the helper of a pool of processes.
    """
    [launcher] = [child for child in children(os.getpid()) if os.getsid(child) == child]
    return launcher


def measure_children(folder: Path) -> dict[str, str]:
    """Return the variable that has coverage measure child processes, beside the data of the suite."""
    data = os.environ.get("COVERAGE_FILE", str(ROOT / ".tool-cache/coverage/data"))
    settings = folder / "coverage-of-children"
    settings.write_text(
        f"[run]\nbranch = true\nparallel = true\ndata_file = {data}\npatch = _exit, fork\n"
        f"source = {ROOT / 'src'}, {ROOT / 'tests'}\ndisable_warnings = no-data-collected\n"
    )
    return {"COVERAGE_PROCESS_START": str(settings)}


def main() -> None:
    """Choose the kernel, act and print the answer or the code of the refusal."""
    kernel, *arguments = sys.argv[1:]
    if (rule := KERNELS[kernel]) is not None:
        install(*rule)
    if kernel in ("other-machine", "keeps-its-name"):
        # Ask for the name that a 32-bit program sees. A refusal leaves the name as it is.
        ctypes.CDLL(None).personality(8)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        print(perform(*arguments))
    except HarnessRefusal as refused:
        print(refused.code)


if __name__ == "__main__":
    main()
