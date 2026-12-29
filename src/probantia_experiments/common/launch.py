# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — runs of a step
"""Start one step for a launcher that keeps the record of a run.

A launcher finds this harness in the metadata of the package, by the entry point ``isolated-step``
of the group ``probantia.harnesses``, and hands over plain values. :func:`start` runs the program
with :func:`probantia_experiments.common.harness.run_step`, under the same frame, the same isolation
and the same bounds. This package does not import the launcher.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from probantia_experiments.common.harness import Ending, Limits, run_step
from probantia_experiments.common.refusal import HarnessRefusal

__all__ = ["StartedStep", "start"]


@dataclass(frozen=True)
class StartedStep:
    """How a started step ended.

    Attributes
    ----------
    ending : Ending | Literal["unobserved"]
        The ending of a :class:`probantia_experiments.common.harness.StepReport`, or ``unobserved``
        when the isolating process was ended from outside before the step ended.
    code : int | None
        The exit status or the number of the signal; None for every other ending.
    stdout : bytes
        What the step wrote to its standard output; empty when its end was not observed.
    stderr : bytes
        What it wrote to its standard error; empty when its end was not observed.
    """

    ending: Ending | Literal["unobserved"]
    code: int | None
    stdout: bytes
    stderr: bytes


def start(
    frame: Path,
    frame_sha256: str,
    command: Sequence[str],
    *,
    folder: Path,
    seconds: int,
    output_bytes: int,
    environment: Mapping[str, str],
    release: Path | None,
) -> StartedStep:
    """Run a program as one isolated step and return how it ended.

    Parameters
    ----------
    frame : Path
        The sealed frame.
    frame_sha256 : str
        The SHA-256 that the frame must have.
    command : Sequence[str]
        The program, by its absolute path, and its arguments.
    folder : Path
        The working directory of the step.
    seconds : int
        The time that the step may take, 1 second to seven days.
    output_bytes : int
        The bytes that it may write to its two outputs together, up to 256 MiB.
    environment : Mapping[str, str]
        Every variable that it sees.
    release : Path | None
        The release of the secret, for a frame with randomness.

    Returns
    -------
    StartedStep
        How the step ended and what it wrote.

    Raises
    ------
    HarnessRefusal
        Any refusal of :func:`probantia_experiments.common.harness.run_step` except
        ``isolation_lost``. The step was not started then.

    Examples
    --------
    >>> import hashlib, json, sys, tempfile
    >>> with tempfile.TemporaryDirectory() as folder:
    ...     plan, frame = Path(folder, "plan.md"), Path(folder, "frame.json")
    ...     _ = plan.write_text("Say hello.")
    ...     listed = {"name": plan.name, "sha256": hashlib.sha256(plan.read_bytes()).hexdigest()}
    ...     _ = frame.write_text(
    ...         json.dumps(
    ...             {
    ...                 "format": "sealed-frame-1",
    ...                 "experiment": "greeting",
    ...                 "author": "jonas",
    ...                 "documents": [listed],
    ...                 "network": False,
    ...                 "randomness": None,
    ...             }
    ...         )
    ...     )
    ...     step = start(
    ...         frame,
    ...         hashlib.sha256(frame.read_bytes()).hexdigest(),
    ...         (sys.executable, "-c", "print('hello')"),
    ...         folder=Path(folder),
    ...         seconds=600,
    ...         output_bytes=1000,
    ...         environment={},
    ...         release=None,
    ...     )
    >>> step.ending, step.code, step.stdout.split()
    ('exited', 0, [b'hello'])
    """
    limits = Limits(seconds, output_bytes)
    try:
        report = run_step(
            frame,
            frame_sha256,
            command,
            folder=folder,
            limits=limits,
            environment=environment,
            release=release,
        )
    except HarnessRefusal as refusal:
        if refusal.code != "isolation_lost":
            raise
        return StartedStep("unobserved", None, b"", b"")
    return StartedStep(report.ending, report.code, report.stdout, report.stderr)
