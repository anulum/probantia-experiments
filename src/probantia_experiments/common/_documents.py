# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — documents of the harness
"""Read a file within its bounds and take a closed JSON document apart."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path

from probantia_experiments._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia_experiments.common.refusal import HarnessRefusal

#: The largest file that the harness reads.
MAX_FILE_BYTES = 16 * 1024 * 1024
#: The largest JSON document: a frame, a release or the record of a custodian.
MAX_DOCUMENT_BYTES = 1024 * 1024
#: A name of an experiment, a person or a stream.
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/@:-]{0,127}")
#: A SHA-256, or a secret of 32 bytes, in lowercase hexadecimal.
HEX64 = re.compile(r"[0-9a-f]{64}")


def read_file(path: Path, where: str) -> bytes:
    """Return the bytes of a regular file and refuse a link, a pipe, a device and a file too large."""
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise HarnessRefusal("file_not_readable", f"{where} is no regular file")
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                data = stream.read(MAX_FILE_BYTES + 1)
        finally:
            os.close(descriptor)
    except (OSError, ValueError):  # a name with a null byte is a ValueError
        raise HarnessRefusal("file_not_readable", f"{where} cannot be read") from None
    if len(data) > MAX_FILE_BYTES:
        raise HarnessRefusal("file_not_readable", f"{where} is larger than 16 MiB")
    return data


def parse_document(data: bytes, where: str) -> JsonValue:
    """Return the value of a strict JSON document."""
    try:
        return parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)
    except StrictJsonError as error:
        raise HarnessRefusal("document_not_strict", f"{where}: {error.detail}") from None


def members(value: JsonValue, where: str, *names: str) -> list[JsonValue]:
    """Return the members of an object in the order asked for, and refuse any other population."""
    if not isinstance(value, dict) or value.keys() != set(names):
        listed = ", ".join(names)
        raise HarnessRefusal("document_malformed", f"{where} must have the members {listed}")
    return [value[name] for name in names]


def matching(value: JsonValue, where: str, pattern: re.Pattern[str]) -> str:
    """Return a string of the given form."""
    if not isinstance(value, str) or pattern.fullmatch(value) is None:
        raise HarnessRefusal("document_malformed", f"{where} has another form")
    return value
