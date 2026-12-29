# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — reading a document file
"""Read a file within its bounds and parse it as strict JSON."""

from __future__ import annotations

import errno
import os
import stat
from pathlib import Path

from probantia_experiments._strict_json import JsonValue, StrictJsonError, parse_strict
from probantia_experiments.refusal import DocumentError

MAX_DOCUMENT_BYTES = 16 * 1024 * 1024


def read_document_file(path: Path) -> bytes:
    """Read at most one byte more than a document may have.

    The path must name a regular file that has one name. A symbolic link, a folder, a pipe, a
    socket or a device is refused with ``not_regular_file``, and a file with a second name,
    through which it could change, with ``not_single_link``. A file that cannot be opened or read
    raises ``OSError``. The caller's parser refuses content that is too long.
    """
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    except OSError as error:
        if error.errno == errno.ELOOP and path.is_symlink():  # and no circle of links before it
            raise DocumentError("not_regular_file", "the path is a symbolic link") from error
        if error.errno == errno.ENXIO:  # a socket cannot be opened at all
            raise DocumentError("not_regular_file", "the path is no regular file") from error
        raise
    try:
        found = os.fstat(descriptor)
        if not stat.S_ISREG(found.st_mode):
            raise DocumentError("not_regular_file", "the path is no regular file")
        if found.st_nlink != 1:
            raise DocumentError("not_single_link", "the file has a second name")
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            return handle.read(MAX_DOCUMENT_BYTES + 1)
    finally:
        os.close(descriptor)


def parse_document(data: bytes) -> JsonValue:
    """Parse the bytes of one file as strict JSON and refuse them with the code of the parser."""
    try:
        return parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)
    except StrictJsonError as error:
        raise DocumentError(error.code, error.detail) from None
