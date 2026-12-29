# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — launcher of an isolated step
"""Isolate this process from the network and start one step of an experiment in it.

:mod:`probantia_experiments.common.harness` runs this file as a program of its own, so it imports
the standard library only. Three processes take part. The launcher enters new namespaces for users,
processes and, unless the frame declares a network, the network, and proves with a real connection
that the network is gone. Its child is the first process of the new process namespace: when it ends,
the kernel ends every process of the step, whatever session or group they moved to. The child of
that one refuses itself new sockets, proves it and becomes the step.

Each of them reports one word to the harness, through a pipe that the step does not inherit.
"""

from __future__ import annotations

import ctypes
import errno
import os
import signal
import socket
import struct
import sys
import threading
from typing import NoReturn

#: By machine: its number in the kernel's audit interface, then its system calls socket and socketpair.
MACHINES = {"x86_64": (0xC000003E, 41, 53), "aarch64": (0xC00000B7, 198, 199)}
#: The system call io_uring_setup, which has one number on every machine.
IO_URING_SETUP = 425
#: Where the numbers of another calling convention of x86_64 begin.
OTHER_CONVENTION = 0x40000000
#: Offsets into the kernel's record of a system call: number, machine, lower half of the second argument.
NUMBER, MACHINE, SECOND = 0, 4, 24
#: Instructions of the filter: load a word, mask it, compare it, answer.
LOAD, MASK, EQUAL, AT_LEAST, ANSWER = 0x20, 0x54, 0x15, 0x35, 0x06
#: The two answers of the filter.
ALLOW, REFUSE = 0x7FFF0000, 0x00050000 | errno.EPERM
#: Operations of prctl.
SET_SECCOMP, SET_NO_NEW_PRIVILEGES, FILTER_MODE = 22, 38, 2
#: The bits of a socket's type without its flags.
TYPE_BITS = 0xF
#: The longest wait for the connection that must fail, in seconds.
PATIENCE = 60


def main() -> None:
    """Isolate, start the step and wait until every process of it has ended."""
    report, lifeline = map(int, sys.argv[1:])
    os.set_inheritable(report, False)
    os.set_inheritable(lifeline, False)
    port, count, *rest = sys.stdin.buffer.read().split(b"\0")
    command, variables = rest[: int(count)], rest[int(count) :]
    machine = MACHINES.get(os.uname().machine)
    if machine is None:
        end(report, "isolation_not_available")
    try:
        os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWPID | (os.CLONE_NEWNET if port else 0))
    except OSError:
        end(report, "isolation_not_available")
    if port and connection_error(int(port)) != errno.ENETUNREACH:
        end(report, "network_not_isolated")
    # The child never comes back from keep, so only this process waits.
    first = os.fork() or keep(report, lifeline, command, variables, machine if port else None)
    os.waitpid(first, 0)


def end(report: int, word: str) -> NoReturn:
    """Report one word and end this process at once."""
    os.write(report, word.encode("ascii") + b"\n")
    os._exit(0)


def connection_error(port: int) -> int:
    """Return the error number of a connection to the harness, and 0 when it succeeds."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(PATIENCE)
        return probe.connect_ex(("127.0.0.1", port))


def keep(
    report: int,
    lifeline: int,
    command: list[bytes],
    variables: list[bytes],
    machine: tuple[int, int, int] | None,
) -> NoReturn:
    """Be the first process of the namespace: start the step, collect orphans, report the end."""
    if os.getpid() != 1:
        end(report, "processes_not_isolated")
    step = os.fork() or become(report, command, variables, machine)  # the child is the step now
    threading.Thread(target=watch, args=(lifeline,), daemon=True).start()
    while (ended := os.wait())[0] != step:
        pass
    end(report, f"ended {ended[1]}")


def watch(lifeline: int) -> None:
    """End this process, and with it the step, when the harness closes its end or ends itself."""
    os.read(lifeline, 1)
    os._exit(0)


def become(
    report: int,
    command: list[bytes],
    variables: list[bytes],
    machine: tuple[int, int, int] | None,
) -> NoReturn:
    """Turn this process into the step."""
    os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
    system = ctypes.CDLL(None)
    system.prctl(SET_NO_NEW_PRIVILEGES, *map(ctypes.c_ulong, (1, 0, 0, 0)))
    if machine is not None:
        refuse_sockets(system, *machine)
        if not all(map(refused, (socket.AF_INET, socket.AF_UNIX))):
            end(report, "sockets_not_refused")
    for number in signal.valid_signals() - {signal.SIGKILL, signal.SIGSTOP}:
        signal.signal(number, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_SETMASK, ())
    environment = dict(entry.split(b"=", 1) for entry in variables)
    try:
        os.execve(command[0], command, environment)  # nosec B606  # The purpose of this program.
    except OSError:
        end(report, "step_not_startable")


def refuse_sockets(system: ctypes.CDLL, machine: int, new_socket: int, new_pair: int) -> None:
    """Install a filter that this process and its descendants can never remove.

    It refuses to make a socket and to set up a ring of asynchronous calls, which could make one.
    A pair of connected stream sockets stays possible, because it leads nowhere else; a pair of
    another type is refused, because it can be connected again. Every call by the convention of
    another machine is refused as a whole.
    """
    program = (
        (LOAD, 0, 0, MACHINE),
        (EQUAL, 0, 9, machine),
        (LOAD, 0, 0, NUMBER),
        (AT_LEAST, 7, 0, OTHER_CONVENTION),
        (EQUAL, 6, 0, new_socket),
        (EQUAL, 5, 0, IO_URING_SETUP),
        (EQUAL, 0, 3, new_pair),
        (LOAD, 0, 0, SECOND),
        (MASK, 0, 0, TYPE_BITS),
        (EQUAL, 0, 1, socket.SOCK_STREAM),
        (ANSWER, 0, 0, ALLOW),
        (ANSWER, 0, 0, REFUSE),
    )
    code = b"".join(struct.pack("=HBBI", *instruction) for instruction in program)
    held = ctypes.create_string_buffer(code, len(code))
    header = struct.pack("@HP", len(program), ctypes.addressof(held))
    system.prctl(SET_SECCOMP, ctypes.c_ulong(FILTER_MODE), header)


def refused(family: socket.AddressFamily) -> bool:
    """Return whether this process is refused a new socket of a family."""
    try:
        socket.socket(family, socket.SOCK_STREAM).close()
    except PermissionError:
        return True
    return False


if __name__ == "__main__":
    main()
