# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — isolated steps
"""Run real programs as steps and hold them to their frame, against real sockets and processes."""

from __future__ import annotations

import fcntl
import importlib
import json
import os
import pkgutil
import signal
import socket
import sys
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

import harness_process
import probantia_experiments
from frame_documents import seal
from harness_process import answer, measure_children, start
from probantia_experiments import common
from probantia_experiments.common.harness import Limits, StepReport, run_step
from probantia_experiments.common.refusal import HarnessRefusal

#: Tries to reach every address in its first argument, then does the same in a child process.
REACH = """
import json, socket, subprocess, sys
addresses, generation = json.loads(sys.argv[1]), int(sys.argv[2])
def reach(family, kind, address):
    try:
        with socket.socket(getattr(socket, family), getattr(socket, kind)) as probe:
            probe.connect(tuple(address) if isinstance(address, list) else address)
            probe.sendall(b"!")
    except OSError as error:
        return type(error).__name__
    return "reached"
print(json.dumps([reach(*entry) for entry in addresses]), flush=True)
if generation:
    subprocess.run([*sys.orig_argv[:-1], str(generation - 1)], check=True)
"""
#: Locks a file, leaves the lock to a daemon in a session of its own and then does one more thing.
LEAVE_DAEMON = """
import fcntl, os, sys, time
held = open("held", "w")
fcntl.flock(held, fcntl.LOCK_EX)
if os.fork() == 0:
    os.setsid()
    if os.fork() == 0:
        os.closerange(0, 3)
        time.sleep(100000)
    os._exit(0)
os.wait()
"""


@pytest.fixture(autouse=True)
def _measured(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in measure_children(tmp_path_factory.mktemp("coverage")).items():
        monkeypatch.setenv(name, value)


def ample() -> Limits:
    """Return generous bounds, which only the tests of the bounds themselves are meant to reach.

    A step takes well below a second. Two minutes only end one that would never stop, and earlier than the
    five minutes after which the check of the weakened decisions gives up on a variant.
    """
    return Limits(120, 1 << 20)


def run(folder: Path, *command: str, limits: Limits | None = None, **frame: Any) -> StepReport:
    """Run a program under a frame of its own."""
    path, pin = seal(folder, **frame)
    return run_step(path, pin, command, folder=folder, limits=limits or ample())


def python(folder: Path, code: str, *arguments: str, **options: Any) -> StepReport:
    """Run Python code as a step."""
    return run(folder, sys.executable, "-I", "-c", code, *arguments, **options)


def refusal(*arguments: Any, **options: Any) -> HarnessRefusal:
    """Return the refusal of a run."""
    with pytest.raises(HarnessRefusal) as refused:
        run_step(*arguments, **options)
    assert refused.value.__cause__ is None
    return refused.value


def is_free(lock: Path) -> bool:
    """Return whether no process holds the lock of a file."""
    with lock.open("a") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
    return True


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
        try:
            fields = entry.read_text().rpartition(")")[2].split()
        except OSError:  # it ended in the meantime
            continue
        if int(fields[1]) == parent:
            found.append(int(entry.parent.name))
    return found


@pytest.fixture
def listeners(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    """Offer a socket of every kind outside the step, each shown to be reachable from here."""
    monkeypatch.chdir(tmp_path)  # the path of a local socket is short, so it is a relative one
    name = f"\0probantia-{os.getpid()}"
    with (
        socket.create_server(("127.0.0.1", 0)) as stream,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as datagram,
        socket.socket(socket.AF_UNIX) as abstract,
        socket.socket(socket.AF_UNIX) as local,
    ):
        datagram.bind(("127.0.0.1", 0))
        abstract.bind(name)
        local.bind("local")
        abstract.listen()
        local.listen()
        addresses = [
            ("AF_INET", "SOCK_STREAM", stream.getsockname()),
            ("AF_INET", "SOCK_DGRAM", datagram.getsockname()),
            ("AF_UNIX", "SOCK_STREAM", name),
            ("AF_UNIX", "SOCK_STREAM", "local"),
        ]
        for family, kind, address in addresses:
            with socket.socket(getattr(socket, family), getattr(socket, kind)) as probe:
                probe.connect(address)
        yield json.dumps(addresses)


@pytest.mark.parametrize(("network", "outcome"), [(False, "PermissionError"), (True, "reached")])
def test_only_a_declared_network_is_there(
    tmp_path: Path, listeners: str, network: bool, outcome: str
) -> None:
    """Reach a numeric address and a local socket from a step and its descendants, or none of them."""
    report = python(tmp_path, REACH, listeners, "2", network=network)
    assert (report.ending, report.code, report.stderr) == ("exited", 0, b"")
    assert report.network is network
    assert list(map(json.loads, report.stdout.splitlines())) == [[outcome] * 4] * 3


@pytest.mark.parametrize("network", [False, True])
def test_a_step_has_namespaces_of_its_own(tmp_path: Path, network: bool) -> None:
    """Share the network of the harness only when the frame declares it, and the processes never."""
    code = "import os; print(*(os.readlink('/proc/self/ns/' + n) for n in ('net', 'pid', 'user')))"
    own = [os.readlink(f"/proc/self/ns/{name}") for name in ("net", "pid", "user")]
    report = python(tmp_path, code, network=network)
    shared = [
        mine == theirs for mine, theirs in zip(own, report.stdout.decode().split(), strict=True)
    ]
    assert shared == [network, False, False]
    if not network:
        interfaces = (
            run(tmp_path, "/bin/cat", "/proc/self/net/dev").stdout.decode().splitlines()[2:]
        )
        assert [line.split(":")[0].strip() for line in interfaces] == ["lo"]


def test_no_other_way_to_a_socket_is_left(tmp_path: Path) -> None:
    """Refuse the calls that could stand in for a socket, and keep the connected pair."""
    code = """
import ctypes, os, socket, sys
def attempt(action):
    try: return action() and "made"
    except OSError as error: return type(error).__name__
def call(number, *arguments):
    system = ctypes.CDLL(None, use_errno=True)
    result = system.syscall(ctypes.c_long(number), *arguments)
    if result < 0: raise OSError(ctypes.get_errno(), "refused")
    return True
def pair():
    left, right = socket.socketpair()
    left.sendall(b"across"); return right.recv(6) == b"across"
print(attempt(pair))
print(attempt(lambda: socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)))
print(attempt(lambda: socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)))
print(attempt(lambda: socket.socket(socket.AF_NETLINK, socket.SOCK_RAW)))
print(attempt(lambda: call(425, 8, ctypes.create_string_buffer(256))))
print(attempt(lambda: call(0x40000000 + int(sys.argv[1]), 2, 1, 0)))
"""
    number = {"x86_64": "41", "aarch64": "198"}[os.uname().machine]
    report = python(tmp_path, code, number)
    assert (report.code, report.stderr) == (0, b"")
    assert report.stdout.decode().split() == ["made", *["PermissionError"] * 5]


@pytest.mark.skipif(os.uname().machine != "x86_64", reason="another machine has no such calls")
def test_the_calls_of_a_32_bit_program_are_refused(tmp_path: Path) -> None:
    """Refuse a socket that is asked for in the way of the older machine."""
    code = """
import ctypes, mmap
page = mmap.mmap(-1, 4096, prot=mmap.PROT_READ | mmap.PROT_WRITE | mmap.PROT_EXEC)
page.write(bytes.fromhex("53b867010000bb02000000b901000000ba00000000cd805bc3"))
print(ctypes.CFUNCTYPE(ctypes.c_int)(ctypes.addressof(ctypes.c_char.from_buffer(page)))())
"""
    report = python(tmp_path, code)
    # A kernel without such calls ends the program.
    assert report.stdout == b"-1\n" or report.ending == "signalled"


def test_a_step_starts_clean(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give a step its declared variables, no input, no other file, no privilege and usual signals."""
    code = """
import os, pathlib, sys
status = dict(line.split(":", 1) for line in open("/proc/self/status"))
found = 0
for entry in pathlib.Path("/proc").glob("[0-9]*/environ"):
    try: found += b"of-the-harness-only" in entry.read_bytes()
    except OSError: pass
print(sorted(os.environ.items()), os.readlink("/proc/self/fd/0"), sys.stdin.read() == "", found)
print(sorted(os.listdir("/proc/self/fd"))[:-1], pathlib.Path.cwd().name)
print(*(int(status[name], 16) for name in ("SigIgn", "SigBlk", "CapEff", "NoNewPrivs")))
"""
    monkeypatch.setenv("PRIVATE", "of-the-harness-only")
    path, pin = seal(tmp_path)
    (tmp_path / "work").mkdir()
    declared = {"TEXT": "a=b\nc", "LC_ALL": "C.UTF-8"}
    before = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM})
    ignored = signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try:
        report = run_step(
            path,
            pin,
            ["/bin/sh", "-c", 'trap - PIPE; exec "$0" -E -c "$1"', sys.executable, code],
            folder=tmp_path / "work",
            limits=ample(),
            environment=declared,
        )
    finally:
        signal.signal(signal.SIGHUP, ignored)
        signal.pthread_sigmask(signal.SIG_SETMASK, before)
    assert report.stderr == b""
    variables, files, bits = report.stdout.decode().splitlines()
    assert variables.replace(", ('PWD', " + repr(str(tmp_path / "work")) + ")", "") == (
        "[('LC_ALL', 'C.UTF-8'), ('TEXT', 'a=b\\nc')] /dev/null True 0"
    )
    assert files == "['0', '1', '2'] work"
    # Python itself ignores SIGPIPE and SIGXFSZ, the signals 13 and 25; nothing else is ignored.
    assert bits == f"{1 << 12 | 1 << 24} 0 0 1"


def test_arguments_and_variables_arrive_as_they_are(tmp_path: Path) -> None:
    """Pass empty arguments and bytes that are no text, and nothing of the harness."""
    path, pin = seal(tmp_path)
    given = ["", "a b", "\udcff", "é"]
    report = run_step(
        path, pin, ["/usr/bin/printf", "[%s]", *given], folder=tmp_path, limits=ample()
    )
    assert report.stdout == b"[][a b][\xff]" + "[é]".encode()
    report = run_step(
        path,
        pin,
        ["/usr/bin/env"],
        folder=tmp_path,
        limits=ample(),
        environment={"X": "", "Y": "é"},
    )
    assert report.stdout == "X=\nY=é\n".encode()
    assert run(tmp_path, "/usr/bin/env").stdout == b""


@pytest.mark.parametrize(
    ("script", "ending", "code"),
    [
        ("exit 0", "exited", 0),
        ("exit 255", "exited", 255),
        ("kill -HUP $$", "signalled", 1),
        ("kill -KILL $$", "signalled", 9),
        ("( (exit 7) & ); sleep 0.5; exit 3", "exited", 3),
        ("exec >&- 2>&-; sleep 0.5; exit 4", "exited", 4),
    ],
)
def test_the_end_of_a_step_is_reported(tmp_path: Path, script: str, ending: str, code: int) -> None:
    """Report the status of the program itself, not that of an orphan or of a closed output."""
    path, pin = seal(tmp_path)
    report = run_step(path, pin, ["/bin/sh", "-c", script], folder=tmp_path, limits=ample())
    assert (report.ending, report.code) == (ending, code)
    assert (report.frame_sha256, report.stdout, report.stderr) == (pin, b"", b"")


def test_the_output_is_bounded(tmp_path: Path) -> None:
    """Keep an output of exactly the bound, and the beginning of a longer one, over both outputs."""
    code = """
import os, sys, time
os.write(1, b"a" * 6); os.write(2, b"b" * int(sys.argv[1])); time.sleep(0.5); sys.exit(3)
"""
    report = python(tmp_path, code, "2", limits=Limits(120, 8))
    assert (report.ending, report.code) == ("exited", 3)
    assert (report.stdout, report.stderr) == (b"aaaaaa", b"bb")
    report = python(tmp_path, code, "3", limits=Limits(120, 8))
    assert (report.ending, report.code) == ("output_limit", None)
    assert (report.stdout, report.stderr) == (b"aaaaaa", b"bb")
    report = python(tmp_path, code, "3", limits=Limits(120, 5))
    assert (report.ending, report.stdout, report.stderr) == ("output_limit", b"aaaaa", b"")


@pytest.mark.parametrize(
    ("last", "limits", "ending"),
    [
        ("", (120, 1 << 20), "exited"),
        ("time.sleep(100000)", (5, 0), "time_limit"),
        ("os.write(2, bytes(11)); time.sleep(100000)", (120, 10), "output_limit"),
    ],
)
def test_no_process_outlives_its_step(
    tmp_path: Path, last: str, limits: tuple[int, int], ending: str
) -> None:
    """End a daemon in a session of its own with the step, however the step ends."""
    lock = tmp_path / "held"
    lock.touch()
    report = python(tmp_path, LEAVE_DAEMON + last, limits=Limits(*limits))
    assert report.ending == ending
    assert is_free(lock)


@pytest.mark.parametrize(
    ("seconds", "output"),
    [(0, 1), (604801, 1), (float("nan"), 1), (1, -1), (1, 268435457)],
)
def test_a_bound_outside_its_range_is_refused(seconds: Any, output: int) -> None:
    """Accept 1 second to seven days and 0 to 256 MiB, and nothing outside."""
    assert Limits(604800, 268435456) != Limits(1, 0)
    with pytest.raises(HarnessRefusal, match="limits_invalid"):
        Limits(seconds, output)


COMMITTED = {"commitment_sha256": "5" * 64, "custodian": "a.keeper"}
TOUCH = ["/usr/bin/touch", "ran"]
REFUSED: list[tuple[str, dict[str, Any], dict[str, Any], str]] = [
    ("another-pin", {}, {"pin": "0" * 64}, "frame_not_pinned"),
    ("no-release", {"randomness": COMMITTED}, {}, "release_missing"),
    ("needless-release", {}, {"release": Path("frame.json")}, "randomness_not_declared"),
    ("another-file", {"randomness": COMMITTED}, {"release": Path("frame.json")}, "document_malformed"),
    ("no-program", {}, {"command": []}, "command_invalid"),
    ("relative-program", {}, {"command": ["touch", "ran"]}, "command_invalid"),
    ("null-in-argument", {}, {"command": [*TOUCH, "a\0b"]}, "command_invalid"),
    ("no-bytes-for-it", {}, {"command": [*TOUCH, "\ud800"]}, "command_invalid"),
    ("no-name", {}, {"environment": {"": "x"}}, "command_invalid"),
    ("equals-in-name", {}, {"environment": {"A": "x", "B=C": "x"}}, "command_invalid"),
    ("null-in-variable", {}, {"environment": {"A": "\0"}}, "command_invalid"),
    ("missing-program", {}, {"command": ["/nonexistent/program"]}, "step_not_startable"),
    ("missing-program-online", {"network": True}, {"command": ["/nonexistent"]}, "step_not_startable"),
    ("missing-folder", {}, {"folder": Path("nonexistent")}, "step_not_startable"),
    ("impossible-folder", {}, {"folder": Path("a\0b")}, "step_not_startable"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("frame", "options", "code"), [case[1:] for case in REFUSED], ids=[case[0] for case in REFUSED]
)
def test_nothing_runs_when_a_run_is_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    frame: dict[str, Any],
    options: dict[str, Any],
    code: str,
) -> None:
    """Refuse before the program of the step has done anything."""
    monkeypatch.chdir(tmp_path)
    path, pin = seal(tmp_path, **frame)
    usual = {"frame": path, "pin": pin, "command": TOUCH, "folder": tmp_path, "limits": ample()}
    assert refusal(**usual | options).code == code
    assert not (tmp_path / "ran").exists()


@pytest.mark.parametrize(
    ("kernel", "network", "outcome"),
    [
        ("usual", False, "exited 0"),
        ("other-machine", False, "isolation_not_available"),
        ("other-machine", True, "isolation_not_available"),
        ("no-namespaces", False, "isolation_not_available"),
        ("no-namespaces", True, "isolation_not_available"),
        ("idle-namespaces", False, "network_not_isolated"),
        ("idle-namespaces", True, "processes_not_isolated"),
        ("idle-filter", False, "sockets_not_refused"),
        ("idle-filter", True, "exited 0"),
        ("no-network-anywhere", False, "proof_not_possible"),
        ("no-network-anywhere", True, "exited 0"),
        ("another-reason-inside", False, "network_not_isolated"),
    ],
)
def test_an_isolation_that_is_not_in_force_is_refused(
    tmp_path: Path, kernel: str, network: bool, outcome: str
) -> None:
    """Refuse where the system denies the isolation, only claims to grant it, or leaves it unproved."""
    path, pin = seal(tmp_path, network=network)
    assert answer(kernel, "run", path, pin, tmp_path, *TOUCH) == (0, outcome)
    assert (tmp_path / "ran").exists() is outcome.startswith("exited")


def test_a_step_cannot_run_a_step_without_a_network(tmp_path: Path) -> None:
    """Refuse where no connection is possible anyway, because its absence proves nothing there."""
    inner = tmp_path / "inner"
    inner.mkdir()
    path, pin = seal(tmp_path)
    program = Path(harness_process.__file__)
    report = run_step(
        path,
        pin,
        [sys.executable, str(program), "usual", "run", *map(str, seal(inner)), str(inner), *TOUCH],
        folder=tmp_path,
        limits=ample(),
        environment={"PYTHONPATH": str(Path(probantia_experiments.__file__).parents[1])},
    )
    assert (report.stdout, report.stderr) == (b"proof_not_possible\n", b"")


@pytest.mark.parametrize("number", [signal.SIGKILL, signal.SIGINT])
def test_a_step_ends_with_its_harness(tmp_path: Path, number: signal.Signals) -> None:
    """End every process of a step when the harness is killed or interrupted."""
    lock = tmp_path / "held"
    lock.touch()
    code = LEAVE_DAEMON + "time.sleep(100000)"
    command = [sys.executable, "-I", "-c", code]
    with start("usual", "run", *seal(tmp_path), tmp_path, *command) as harness:
        wait_until(lambda: not is_free(lock))
        harness.send_signal(number)
        assert harness.wait(300) == -number
        wait_until(lambda: is_free(lock))


def _launcher(lock: Path) -> int:
    """Wait until the step of this process holds the lock and return the process that isolates it.

    It leads a session of its own. Another test may have left a child here too, such as the helper of
    a pool of processes.
    """
    wait_until(lambda: not is_free(lock))
    [launcher] = [child for child in children(os.getpid()) if os.getsid(child) == child]
    return launcher


def test_a_step_whose_first_process_is_killed_is_refused(tmp_path: Path) -> None:
    """Report no result when the process that holds the namespace was ended from outside."""
    lock = tmp_path / "held"
    lock.touch()
    with ThreadPoolExecutor(1) as pool:
        running = pool.submit(python, tmp_path, LEAVE_DAEMON + "time.sleep(100000)")
        [first] = children(_launcher(lock))
        os.kill(first, signal.SIGKILL)
        refused = running.exception(300)
    assert isinstance(refused, HarnessRefusal)
    assert refused.code == "isolation_lost"
    assert is_free(lock)


def test_a_step_that_does_not_end_when_told_is_killed(tmp_path: Path) -> None:
    """Kill the isolating processes when they were stopped and cannot follow a bound."""
    lock = tmp_path / "held"
    lock.touch()
    code = """
import fcntl, os, time
held = open("held", "w")
os.setsid() if os.fork() == 0 else time.sleep(100000)
fcntl.flock(held, fcntl.LOCK_EX)
while not os.path.exists("go"): time.sleep(0.02)
os.write(1, b"!")
time.sleep(100000)
"""
    with ThreadPoolExecutor(1) as pool:
        running = pool.submit(python, tmp_path, code, limits=Limits(120, 0))
        os.killpg(_launcher(lock), signal.SIGSTOP)
        (tmp_path / "go").touch()
        assert running.result(300).ending == "output_limit"
    wait_until(lambda: is_free(lock))


def test_every_module_can_be_read_without_an_effect(capfd: pytest.CaptureFixture[str]) -> None:
    """Start nothing when a tool imports the modules, the program that isolates a step included."""
    names = [module.name for module in pkgutil.iter_modules(common.__path__)]
    assert "_launcher" in names
    for name in names:
        importlib.import_module(f"probantia_experiments.common.{name}")
    assert capfd.readouterr() == ("", "")
