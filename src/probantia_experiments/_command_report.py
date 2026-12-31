# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — the reports of the command
"""Write the one JSON report of a command and give each outcome its exit code."""

from __future__ import annotations

import json
from collections.abc import Generator
from contextlib import contextmanager
from typing import NoReturn, TextIO

from probantia_experiments._strict_json import JsonValue
from probantia_experiments.refusal import DocumentError


class FileFault(Exception):
    """A refusal or failure of one file, with the name that the usage gives it."""

    def __init__(self, file: str, cause: DocumentError | OSError) -> None:
        super().__init__(file)
        self.file = file
        self.cause = cause

    def reraise(self) -> NoReturn:
        """Raise the refusal or failure itself, for a caller that handed over the paths."""
        raise self.cause from None


@contextmanager
def named_file(name: str) -> Generator[None]:
    """Name the file at which the work inside stops."""
    try:
        yield
    except (DocumentError, OSError) as error:
        raise FileFault(name, error) from error


def emit(output: TextIO, text: str, code: int) -> int:
    """Write and flush one text; a destination that fails turns the exit code into 3 or higher."""
    try:
        output.write(text)
        output.flush()
    except (OSError, ValueError):
        return max(3, code)
    return code


def report(output: TextIO, content: dict[str, JsonValue], code: int) -> int:
    """Write one report as a line of JSON."""
    return emit(
        output,
        json.dumps(content, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n",
        code,
    )


def invalid_invocation(output: TextIO) -> int:
    """Report arguments that the usage does not know."""
    return report(output, {"status": "invalid_invocation", "code": "invalid_arguments"}, 4)


def fault(output: TextIO, stopped: FileFault) -> int:
    """Report a refusal with its code and detail, or a file that cannot be read."""
    cause = stopped.cause
    if isinstance(cause, DocumentError):
        refused = {"status": "refused", "code": cause.code, "detail": cause.detail}
        return report(output, {**refused, "file": stopped.file}, 2)
    unavailable: dict[str, JsonValue] = {"status": "unavailable", "code": "file_unavailable"}
    return report(output, {**unavailable, "file": stopped.file}, 3)
