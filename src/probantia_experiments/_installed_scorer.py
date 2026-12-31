# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — digest of the installed scorer
"""Name the installed scorer by one digest, which every plan has to state."""

from __future__ import annotations

from collections.abc import Iterator
from hashlib import sha256
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path

from probantia_experiments._strict_json import JsonValue, canonical_sha256


def _sources(folder: Traversable | Path, place: str = "") -> Iterator[tuple[str, JsonValue]]:
    for entry in folder.iterdir():
        if entry.is_dir():
            yield from _sources(entry, f"{place}{entry.name}/")
        elif entry.name.endswith(".py"):
            yield f"{place}{entry.name}", sha256(entry.read_bytes()).hexdigest()


def installed_sha256() -> str:
    """Return the digest of every source file of this package.

    It is the SHA-256 of the canonical JSON object that gives every Python source file by its path
    and the SHA-256 of its bytes.

    Returns
    -------
    str
        The digest in lowercase hexadecimal.

    Examples
    --------
    >>> len(installed_sha256())
    64
    """
    return canonical_sha256(dict(_sources(resources.files("probantia_experiments"))))
