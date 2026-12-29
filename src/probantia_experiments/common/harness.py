# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — runs of a step
"""Run one step of an experiment under its frozen frame.

:func:`run_step` admits the frame first and starts nothing when it is another one, when the secret
of its randomness is missing or when the isolation cannot be proved. The step is a program with a
clean environment, no input, a bounded time and a bounded output. It has no network unless the frame
declares it, and no process of it outlives the call.
"""

from __future__ import annotations

import contextlib
import os
import selectors
import signal
import socket
import subprocess  # nosec B404  # The one place of the package that starts a process.
import sys
import time
from collections.abc import Generator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Literal

from probantia_experiments.common.frame import read_frame
from probantia_experiments.common.randomness import open_release
from probantia_experiments.common.refusal import HarnessRefusal, RefusalCode

__all__ = ["Limits", "StepReport", "run_step"]

type Bound = Literal["time_limit", "output_limit"]
type Ending = Literal["exited", "signalled"] | Bound

_LAUNCHER = Path(__file__).with_name("_launcher.py")
_MAX_SECONDS = 7 * 24 * 3600
_MAX_OUTPUT_BYTES = 256 * 1024 * 1024
#: How long the processes of a step may take to end when they are told to; then they are killed.
_GRACE_SECONDS = 5
_CHUNK = 65536
#: What the launcher reports when it starts no step.
_REFUSALS: dict[bytes, tuple[RefusalCode, str]] = {
    b"isolation_not_available": (
        "isolation_not_available",
        "this system does not grant the namespaces that isolate a step",
    ),
    b"network_not_isolated": (
        "network_not_isolated",
        "the network was still reachable after the isolation",
    ),
    b"processes_not_isolated": (
        "processes_not_isolated",
        "the step would not have had a process namespace of its own",
    ),
    b"sockets_not_refused": (
        "sockets_not_refused",
        "the step would have been able to make a socket",
    ),
    b"step_not_startable": ("step_not_startable", "the program of the step cannot be started"),
}


@dataclass(frozen=True)
class Limits:
    """The bounds of one step.

    Attributes
    ----------
    seconds : int
        The time from the start of the isolation to the end of the step, 1 second to seven days.
    output_bytes : int
        The bytes that the step may write to its two outputs together, up to 256 MiB.

    Raises
    ------
    HarnessRefusal
        ``limits_invalid`` for a bound outside its range.
    """

    seconds: int
    output_bytes: int

    def __post_init__(self) -> None:
        """Refuse a bound outside its range."""
        if not 1 <= self.seconds <= _MAX_SECONDS:
            raise HarnessRefusal("limits_invalid", "the time must be 1 second to seven days")
        if not 0 <= self.output_bytes <= _MAX_OUTPUT_BYTES:
            raise HarnessRefusal("limits_invalid", "the output must be 0 to 256 MiB")


@dataclass(frozen=True)
class StepReport:
    """How one step ended.

    Attributes
    ----------
    frame_sha256 : str
        The digest of the frame under which the step ran.
    network : bool
        Whether the frame declared a network; without it the isolation was proved.
    ending : Ending
        ``exited`` by itself, ``signalled``, or ``time_limit`` or ``output_limit`` at a bound.
    code : int | None
        The exit status or the number of the signal; None when a bound ended the step.
    stdout : bytes
        What the step wrote to its standard output; the beginning when it reached the bound.
    stderr : bytes
        What it wrote to its standard error, bounded together with the standard output.
    """

    frame_sha256: str
    network: bool
    ending: Ending
    code: int | None
    stdout: bytes
    stderr: bytes


def run_step(
    frame: Path,
    pin: str,
    command: Sequence[str],
    *,
    folder: Path,
    limits: Limits,
    environment: Mapping[str, str] | None = None,
    release: Path | None = None,
) -> StepReport:
    """Run a program as a step of the experiment whose frame has the pinned digest.

    Parameters
    ----------
    frame : Path
        The sealed frame.
    pin : str
        The SHA-256 of the frame that the experiment was written for.
    command : Sequence[str]
        The program, by its absolute path, and its arguments. No shell takes part.
    folder : Path
        The working directory of the step.
    limits : Limits
        The bounds of the step.
    environment : Mapping[str, str] | None
        Every variable that the step sees; none by default.
    release : Path | None
        The release of the secret, which a frame with randomness needs and any other refuses.

    Returns
    -------
    StepReport
        How the step ended and what it wrote.

    Raises
    ------
    HarnessRefusal
        The refusals of :func:`probantia_experiments.common.frame.read_frame` and of
        :func:`probantia_experiments.common.randomness.open_release`; ``release_missing`` when the
        frame declares randomness and no release is given; ``command_invalid`` and
        ``step_not_startable`` for a program that cannot run; ``proof_not_possible``,
        ``isolation_not_available``, ``network_not_isolated``, ``processes_not_isolated`` or
        ``sockets_not_refused`` when the isolation cannot be established or proved; and
        ``isolation_lost`` when the isolating process ended before the step did.

    Notes
    -----
    Nothing of the experiment is executed before a refusal other than ``isolation_lost``. There is no
    way to run a step with less isolation than the frame asks for.
    """
    sealed = read_frame(frame, pin)
    if release is not None:
        open_release(release, sealed)
    elif sealed.commitment is not None:
        raise HarnessRefusal(
            "release_missing", "the frame declares randomness and its secret is not released"
        )
    plan = _plan(command, environment or {})
    with contextlib.ExitStack() as held:
        port = b"" if sealed.network else _reachable_port(held)
        bound, words, stdout, stderr = _supervise(port + b"\0" + plan, folder, limits)
    ending, code = _ending(words, bound)
    stdout = stdout[: limits.output_bytes]
    stderr = stderr[: limits.output_bytes - len(stdout)]
    return StepReport(pin, sealed.network, ending, code, stdout, stderr)


def _plan(command: Sequence[str], environment: Mapping[str, str]) -> bytes:
    """Return the program, its arguments and its variables as the launcher reads them."""
    if not command or not Path(command[0]).is_absolute():
        raise HarnessRefusal("command_invalid", "a step starts with the absolute path of a program")
    if not all(environment) or any("=" in name for name in environment):
        raise HarnessRefusal("command_invalid", "a variable has a name, without an equals sign")
    variables = [f"{name}={value}" for name, value in environment.items()]
    try:
        entries = [os.fsencode(entry) for entry in (*command, *variables)]
    except UnicodeEncodeError:
        entries = [b"\0"]
    if any(b"\0" in entry for entry in entries):
        raise HarnessRefusal(
            "command_invalid", "an argument or a variable cannot be given to a program"
        )
    return b"\0".join([b"%d" % len(command), *entries])


def _reachable_port(held: contextlib.ExitStack) -> bytes:
    """Listen on the loopback address and show that it can be reached before the isolation."""
    try:
        listener = held.enter_context(socket.create_server(("127.0.0.1", 0)))
        address: tuple[str, int] = listener.getsockname()
        socket.create_connection(address, timeout=60).close()
    except OSError:
        raise HarnessRefusal(
            "proof_not_possible",
            "no connection is possible here, so its absence in the step would prove nothing",
        ) from None
    return b"%d" % address[1]


@contextlib.contextmanager
def _pipe() -> Generator[tuple[IO[bytes], IO[bytes]]]:
    """Open a pipe without buffers and close what is still open of it at the end."""
    reader, writer = os.pipe()
    with os.fdopen(reader, "rb", 0) as incoming, os.fdopen(writer, "wb", 0) as outgoing:
        yield incoming, outgoing


def _supervise(
    plan: bytes, folder: Path, limits: Limits
) -> tuple[Bound | None, bytes, bytes, bytes]:
    """Run the launcher; return the bound that was reached, its words and the two outputs."""
    with (
        os.fdopen(os.memfd_create("step"), "w+b") as given,
        _pipe() as (words, report),
        _pipe() as (watched, lifeline),
        _pipe() as (stdout, stdout_end),
        _pipe() as (stderr, stderr_end),
    ):
        given.write(plan)
        given.seek(0)
        passed = (report.fileno(), watched.fileno())
        try:
            launcher = subprocess.Popen(  # nosec B603  # The package's own program; no shell.
                [sys.executable, "-I", str(_LAUNCHER), *map(str, passed)],
                stdin=given,
                stdout=stdout_end,
                stderr=stderr_end,
                cwd=folder,
                pass_fds=passed,
                start_new_session=True,
            )
        except (OSError, ValueError):  # a folder with a null byte is a ValueError
            raise HarnessRefusal(
                "step_not_startable", "the folder of the step cannot be entered"
            ) from None
        try:
            for ours in (report, watched, stdout_end, stderr_end):
                ours.close()
            received = {stream.fileno(): bytearray() for stream in (words, stdout, stderr)}
            bound = _receive(received, limits)
        finally:
            lifeline.close()
            _await_end(launcher)
        said, out, err = map(bytes, received.values())
    return bound, said, out, err


def _receive(received: Mapping[int, bytearray], limits: Limits) -> Bound | None:
    """Read every pipe to its end, unless a bound is reached first; return that bound."""
    _, *outputs = received.values()
    timer = os.timerfd_create(time.CLOCK_MONOTONIC, flags=os.TFD_CLOEXEC)
    with os.fdopen(timer, "rb", 0), selectors.DefaultSelector() as selector:
        os.timerfd_settime(timer, initial=limits.seconds)
        for descriptor in (timer, *received):
            selector.register(descriptor, selectors.EVENT_READ)
        remaining = set(received)
        while remaining:
            for key, _ in selector.select():
                if key.fd == timer:
                    return "time_limit"
                data = os.read(key.fd, _CHUNK)
                received[key.fd].extend(data)
                if not data:
                    selector.unregister(key.fd)
                    remaining.remove(key.fd)
            if sum(map(len, outputs)) > limits.output_bytes:
                return "output_limit"
    return None


def _await_end(launcher: subprocess.Popen[bytes]) -> None:
    """Wait for the launcher, which ends when every process of the step has; kill it when late."""
    try:
        launcher.wait(_GRACE_SECONDS)
    except subprocess.TimeoutExpired:
        os.killpg(launcher.pid, signal.SIGKILL)
        launcher.wait()


def _ending(words: bytes, bound: Bound | None) -> tuple[Ending, int | None]:
    """Return how the step ended and with which code, or refuse when it never started."""
    word, _, number = words.partition(b"\n")[0].partition(b" ")
    if word in _REFUSALS:
        raise HarnessRefusal(*_REFUSALS[word])
    if bound is not None:
        return bound, None
    if not number:
        raise HarnessRefusal("isolation_lost", "the isolating process ended before the step did")
    code = os.waitstatus_to_exitcode(int(number))
    return ("signalled", -code) if code < 0 else ("exited", code)
