# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — command line
"""Run the ``probantia-experiments`` command: one entry point, one subcommand group per part.

The command carries the project's name and has five groups:

.. code-block:: text

    probantia-experiments describe
    probantia-experiments improvement score COHORT
    probantia-experiments improvement verify SCORE COHORT
    probantia-experiments study scorer [FILE]
    probantia-experiments study declare PLAN
    probantia-experiments study ask PLAN FOLDER
    probantia-experiments study compare PLAN FIRST SECOND
    probantia-experiments challenge seal DRAFT FILES NEW_FOLDER
    probantia-experiments challenge check BUNDLE
    probantia-experiments challenge score SET KEY ANSWERS
    probantia-experiments boundary scorer [FILE]
    probantia-experiments boundary declare PLAN
    probantia-experiments boundary ask PLAN FOLDER
    probantia-experiments boundary score PLAN FOLDER
    probantia-experiments boundary compare PLAN FIRST SECOND

Everything after the group name goes unchanged to the group's own entry point:
:func:`probantia_experiments.describe.main`, :func:`probantia_experiments.improvement.main`,
:func:`probantia_experiments.study.main`, :func:`probantia_experiments.challenge.main` or
:func:`probantia_experiments.boundary.main`. That entry point writes the report and chooses the exit
code.
"""

from __future__ import annotations

import io
import os
import sys
from collections.abc import Sequence
from typing import Protocol, TextIO

from probantia_experiments import boundary, challenge, describe, improvement, study
from probantia_experiments._command_report import emit, invalid_invocation

__all__ = ["main", "run"]


class _Group(Protocol):
    """The entry point of one subcommand group."""

    def __call__(self, argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
        """Run the group with its own arguments and return its exit code."""
        ...


_GROUPS: dict[str, _Group] = {
    "describe": describe.main,
    "improvement": improvement.main,
    "study": study.main,
    "challenge": challenge.main,
    "boundary": boundary.main,
}


_USAGE = (
    "usage: probantia-experiments GROUP ARGUMENTS\n"
    "groups:\n"
    "  describe     print the declared state of the project\n"
    "  improvement  score a paired improvement over three alternatives\n"
    "  study        hold results against a frozen plan and let the score decide\n"
    "  challenge    find out by planted defects whether a check notices them\n"
    "  boundary     find out whether a model knows where it holds\n"
    "Run 'probantia-experiments GROUP --help' for a group's usage.\n"
    "Exit 0 done, 2 refused, 3 unavailable file, 4 invalid invocation, 5 a score or results that\n"
    "differ, or results that depart from their plan.\n"
)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run one subcommand group and return its exit code.

    Parameters
    ----------
    argv : Sequence[str] | None
        The group name followed by that group's arguments, for example ``describe``.
        Defaults to the process arguments. ``--help`` prints the groups.
    output : TextIO | None
        Report destination, defaulting to standard output. It is passed on to the group.

    Returns
    -------
    int
        The group's exit code. 4, with a JSON ``invalid_invocation`` report, when no
        known group is named. Help exits zero.

    Examples
    --------
    >>> main(["unknown"])
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    4
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"]):
        return emit(stream, _USAGE, 0)
    group = _GROUPS.get(arguments[0]) if arguments else None
    if group is None:
        return invalid_invocation(stream)
    return group(arguments[1:], output=stream)


def run(argv: Sequence[str] | None = None) -> int:
    """Run the command on the standard output of its process; the installed command starts here.

    Parameters
    ----------
    argv : Sequence[str] | None
        The arguments of :func:`main`. Defaults to the process arguments.

    Returns
    -------
    int
        The exit code of :func:`main`, and 3 or higher when standard output is closed or does not
        take the report.

    Notes
    -----
    What standard output refused stays in its buffer. The interpreter would write it again at its
    end, fail and exit with 120. The buffer is therefore emptied into the null device first, and
    standard output leads there afterwards.
    """
    output: TextIO | None = sys.stdout
    if output is None or output.closed:
        return max(3, main(argv, output=io.StringIO()))
    code = main(argv, output=output)
    try:
        output.flush()
    except OSError:
        nowhere = os.open(os.devnull, os.O_WRONLY)
        os.dup2(nowhere, output.fileno())
        os.close(nowhere)
        return max(3, code)
    return code
