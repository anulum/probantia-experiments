# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — the sealed frame
"""Read the sealed frame of an experiment and refuse every other one.

A frame is one JSON document. It names the experiment and its author, lists the documents of the
plan with their digests, says whether the steps have a network, and holds the commitment of the
randomness or null. The digest of its bytes is the identity of the frame: whoever writes an
experiment records that digest, its pin, and :func:`read_frame` accepts nothing else.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from probantia_experiments._strict_json import JsonValue
from probantia_experiments.common._documents import (
    HEX64,
    NAME,
    matching,
    members,
    parse_document,
    read_file,
)
from probantia_experiments.common.refusal import HarnessRefusal

__all__ = ["Commitment", "SealedFrame", "read_frame"]

_FORMAT = re.compile(r"sealed-frame-1")
_FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_MAX_DOCUMENTS = 256


@dataclass(frozen=True)
class Commitment:
    """The commitment to a secret, as the frame holds it.

    Attributes
    ----------
    sha256 : str
        The digest that binds the secret, the experiment and the custodian.
    custodian : str
        Who keeps the secret until the frame is final.
    """

    sha256: str
    custodian: str


@dataclass(frozen=True)
class SealedFrame:
    """A frame whose bytes have the digest that was asked for.

    Attributes
    ----------
    sha256 : str
        The digest of the frame's bytes.
    experiment : str
        The name of the experiment.
    author : str
        Who wrote the frame.
    documents : tuple[str, ...]
        The names of the plan's documents, which lie beside the frame.
    network : bool
        Whether the frame declares a network for the steps.
    commitment : Commitment | None
        The commitment to the secret; None when the frame declares no randomness.
    """

    sha256: str
    experiment: str
    author: str
    documents: tuple[str, ...]
    network: bool
    commitment: Commitment | None


def read_frame(path: Path, pin: str) -> SealedFrame:
    """Return the frame at a path when it is the pinned one and its plan is unchanged.

    Parameters
    ----------
    path : Path
        The frame. The documents that it lists lie in the same folder.
    pin : str
        The SHA-256 of the frame that the experiment was written for, in lowercase hexadecimal.

    Returns
    -------
    SealedFrame
        What the frame declares.

    Raises
    ------
    HarnessRefusal
        ``pin_invalid`` for a pin of another form, ``frame_not_pinned`` for any other frame,
        ``plan_changed`` for a document with other bytes, ``custodian_is_author`` when one name
        stands for both, and ``file_not_readable``, ``document_not_strict`` or
        ``document_malformed`` for a file that is no frame.

    Notes
    -----
    The digest is computed from the bytes that are then read, before anything in them is
    interpreted.
    """
    if HEX64.fullmatch(pin) is None:
        raise HarnessRefusal("pin_invalid", "a pin is a SHA-256 in lowercase hexadecimal")
    data = read_file(path, "the frame")
    if hashlib.sha256(data).hexdigest() != pin:
        raise HarnessRefusal("frame_not_pinned", "the frame has another digest than the pin")
    form, experiment, author, listed, network, randomness = members(
        parse_document(data, "the frame"),
        "the frame",
        "format",
        "experiment",
        "author",
        "documents",
        "network",
        "randomness",
    )
    matching(form, "format", _FORMAT)
    if not isinstance(network, bool):
        raise HarnessRefusal("document_malformed", "network must be true or false")
    signed = matching(author, "author", NAME)
    return SealedFrame(
        sha256=pin,
        experiment=matching(experiment, "experiment", NAME),
        author=signed,
        documents=_unchanged(path.parent, listed),
        network=network,
        commitment=_commitment(randomness, signed),
    )


def _unchanged(folder: Path, listed: JsonValue) -> tuple[str, ...]:
    """Return the names of the listed documents when each of them has the digest listed."""
    if not isinstance(listed, list) or not 1 <= len(listed) <= _MAX_DOCUMENTS:
        raise HarnessRefusal(
            "document_malformed", f"documents must list 1 to {_MAX_DOCUMENTS} documents"
        )
    names: list[str] = []
    for position, entry in enumerate(listed):
        where = f"documents[{position}]"
        name, digest = members(entry, where, "name", "sha256")
        names.append(matching(name, f"{where}.name", _FILE_NAME))
        expected = matching(digest, f"{where}.sha256", HEX64)
        if hashlib.sha256(read_file(folder / names[-1], where)).hexdigest() != expected:
            raise HarnessRefusal("plan_changed", f"{where} has another digest than the frame lists")
    if len(set(names)) != len(names):
        raise HarnessRefusal("document_malformed", "documents names one document twice")
    return tuple(names)


def _commitment(value: JsonValue, author: str) -> Commitment | None:
    """Return the commitment that a frame holds, and refuse the author as custodian."""
    if value is None:
        return None
    digest, name = members(value, "randomness", "commitment_sha256", "custodian")
    custodian = matching(name, "randomness.custodian", NAME)
    if custodian.casefold() == author.casefold():
        raise HarnessRefusal(
            "custodian_is_author", "the author of a frame cannot keep the secret of its randomness"
        )
    return Commitment(matching(digest, "randomness.commitment_sha256", HEX64), custodian)
