# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — custody of a secret
"""Keep the secret of an experiment's randomness and release it once.

The custodian calls :func:`commit_secret` before the frame is sealed and gives the commitment to the
author, who writes it into the frame. When the frame is final, the custodian calls
:func:`release_secret` with its digest. The state is a folder that only the custodian can open:

``secret.json``
    The secret, written before its commitment is known to anybody.
``release.json``
    The one release. It names the digest of the frame and holds the secret; experiments read it.

The release comes into being under its final name in one step, complete, and never replaces another.
Whatever ends the program, there is afterwards either no release or a whole one, and once there is
one no other can be made.
"""

from __future__ import annotations

import contextlib
import os
import re
import secrets
import stat
from pathlib import Path

from probantia_experiments._strict_json import JsonValue, canonical_bytes
from probantia_experiments.common._documents import (
    HEX64,
    NAME,
    matching,
    members,
    parse_document,
    read_file,
)
from probantia_experiments.common.frame import Commitment, read_frame
from probantia_experiments.common.randomness import commitment_sha256
from probantia_experiments.common.refusal import HarnessRefusal

__all__ = ["commit_secret", "release_secret"]

_FORMAT = re.compile(r"committed-secret-1")
_KEPT = "secret.json"
_RELEASE = "release.json"


def commit_secret(folder: Path, experiment: str, custodian: str) -> Commitment:
    """Draw a secret from the operating system, keep it and return its commitment.

    Parameters
    ----------
    folder : Path
        A new folder for this one secret. Its parent folder exists.
    experiment : str
        The name of the experiment, as the frame will write it.
    custodian : str
        Who keeps the secret; anybody but the author of the frame.

    Returns
    -------
    Commitment
        What the frame must hold. The secret is on the disk before this is returned.

    Raises
    ------
    HarnessRefusal
        ``name_invalid`` for a name of another form, ``already_committed`` when the folder exists,
        and ``custody_not_usable`` when the secret cannot be kept there.
    """
    if NAME.fullmatch(experiment) is None or NAME.fullmatch(custodian) is None:
        raise HarnessRefusal("name_invalid", "the experiment or the custodian has another form")
    secret = secrets.token_bytes(32)
    record: JsonValue = {
        "custodian": custodian,
        "experiment": experiment,
        "format": "committed-secret-1",
        "secret": secret.hex(),
    }
    try:
        folder.mkdir(mode=0o700)
        _write(folder / _KEPT, canonical_bytes(record))
        _synchronise(folder)
        _synchronise(folder.parent)
    except FileExistsError:
        raise HarnessRefusal("already_committed", "every secret has a new folder") from None
    except (OSError, ValueError):  # a folder with a null byte is a ValueError
        raise HarnessRefusal("custody_not_usable", "the secret cannot be kept there") from None
    return Commitment(commitment_sha256(experiment, custodian, secret), custodian)


def release_secret(folder: Path, frame: Path, pin: str) -> Path:
    """Release the secret for the final frame, once and for ever.

    Parameters
    ----------
    folder : Path
        The folder of the secret.
    frame : Path
        The final frame.
    pin : str
        The digest under which the custodian received the final frame.

    Returns
    -------
    Path
        The release, ``release.json`` in the folder. It is on the disk before this is returned.

    Raises
    ------
    HarnessRefusal
        The refusals of :func:`probantia_experiments.common.frame.read_frame`;
        ``randomness_not_declared`` for a frame without a commitment; ``commitment_not_in_frame``
        for a frame that was sealed with any other commitment, or for another experiment or
        custodian; ``already_released`` for every call after the first release, whatever frame it
        names; and ``custody_not_usable`` when the folder is open to others or cannot be written.

    Notes
    -----
    After a crash, look for ``release.json``. When it is there, the release was made and this is it;
    a further call is refused. When it is missing, no release was made. A file whose name begins
    with ``unfinished-`` is what a crash left of an attempt, and no release.
    """
    sealed = read_frame(frame, pin)
    if sealed.commitment is None:
        raise HarnessRefusal("randomness_not_declared", "the frame declares no randomness")
    secret = _kept_secret(folder, sealed.experiment, sealed.commitment)
    record: JsonValue = {"format": "secret-release-1", "frame_sha256": pin, "secret": secret}
    release = folder / _RELEASE
    unfinished = folder / f"unfinished-{secrets.token_hex(8)}"
    try:
        with contextlib.ExitStack() as after:
            after.callback(unfinished.unlink, missing_ok=True)
            _write(unfinished, canonical_bytes(record))
            os.link(unfinished, release)
        _synchronise(folder)
    except FileExistsError:
        raise HarnessRefusal("already_released", "a secret is released once") from None
    except OSError:
        raise HarnessRefusal("custody_not_usable", "the release cannot be written") from None
    return release


def _kept_secret(folder: Path, experiment: str, commitment: Commitment) -> str:
    """Return the secret of the folder when it is the one that a frame was sealed with."""
    try:
        entry = folder.stat()
    except (OSError, ValueError):
        raise HarnessRefusal("custody_not_usable", "the folder cannot be read") from None
    if entry.st_uid != os.geteuid() or entry.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise HarnessRefusal("custody_not_usable", "others can open the folder of the secret")
    form, name, keeper, value = members(
        parse_document(read_file(folder / _KEPT, "the secret"), "the secret"),
        "the secret",
        "format",
        "experiment",
        "custodian",
        "secret",
    )
    matching(form, "format", _FORMAT)
    secret = matching(value, "secret", HEX64)
    kept_for = matching(name, "experiment", NAME)
    custodian = matching(keeper, "custodian", NAME)
    digest = commitment_sha256(kept_for, custodian, bytes.fromhex(secret))
    if (kept_for, Commitment(digest, custodian)) != (experiment, commitment):
        raise HarnessRefusal(
            "commitment_not_in_frame", "the frame was sealed without the commitment to this secret"
        )
    return secret


def _write(path: Path, data: bytes) -> None:
    """Write a new file that only its owner can read, down to the disk."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _synchronise(folder: Path) -> None:
    """Write the names in a folder down to the disk."""
    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
