# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — random numbers from a released secret
r"""Derive every random number of an experiment from one released secret.

A frame that declares randomness holds a commitment to a secret that nobody but its custodian knows
before the frame is final. :func:`open_release` accepts the secret only for that frame and only when
it matches the commitment. Every use of randomness then takes a stream of its own, by name, so the
numbers of one use never depend on how many another use has drawn.

The derivation uses SHA-256 and HMAC-SHA256 only, and any other program can repeat it. ``||`` joins
bytes, names are written in ASCII, and the two labels end with a null byte:

.. code-block:: text

    commitment = SHA-256("probantia-experiments commitment 1\0"
                         || experiment || "\0" || custodian || "\0" || secret)
    key(name)  = HMAC-SHA256(secret, "probantia-experiments stream 1\0"
                         || the 32 bytes of the frame's digest || name)
    block(i)   = HMAC-SHA256(key(name), i as 8 bytes, most significant first)     i = 0, 1, 2, ...
"""

from __future__ import annotations

import hashlib
import hmac
import re
from collections.abc import Iterable
from pathlib import Path

from probantia_experiments.common._documents import (
    HEX64,
    NAME,
    matching,
    members,
    parse_document,
    read_file,
)
from probantia_experiments.common.frame import SealedFrame
from probantia_experiments.common.refusal import HarnessRefusal

__all__ = ["Randomness", "Stream", "commitment_sha256", "open_release"]

_FORMAT = re.compile(r"secret-release-1")
_BLOCK_VALUES = 1 << 256


def commitment_sha256(experiment: str, custodian: str, secret: bytes) -> str:
    """Return the commitment that binds a secret to an experiment and to its custodian.

    Parameters
    ----------
    experiment : str
        The name of the experiment.
    custodian : str
        Who keeps the secret.
    secret : bytes
        The 32 bytes of the secret.

    Returns
    -------
    str
        The SHA-256 in lowercase hexadecimal, as the frame holds it.
    """
    named = b"\0".join([experiment.encode(), custodian.encode(), secret])
    return hashlib.sha256(b"probantia-experiments commitment 1\0" + named).hexdigest()


class Stream:
    """Random numbers of one named use, in a fixed order.

    Parameters
    ----------
    key : bytes
        The key of the stream, as :class:`Randomness` derives it.

    Examples
    --------
    >>> stream = Stream(bytes(32))
    >>> [stream.below(6) for _ in range(8)]
    [2, 3, 5, 3, 3, 2, 4, 2]
    """

    def __init__(self, key: bytes) -> None:
        self._key = key
        self._drawn = 0

    def block(self) -> bytes:
        """Return the next 32 bytes of the stream.

        Returns
        -------
        bytes
            The next block. Every other method takes whole blocks as well.
        """
        block = hmac.digest(self._key, self._drawn.to_bytes(8), "sha256")
        self._drawn += 1
        return block

    def below(self, bound: int) -> int:
        """Return a whole number from 0 up to, and without, a bound; each is equally likely.

        A block is read as a number, most significant byte first. A block at or above the largest
        multiple of the bound is passed over, and the remainder of the first other one is the
        answer.

        Parameters
        ----------
        bound : int
            From 1 to 2 to the power of 256.

        Returns
        -------
        int
            The number drawn.

        Raises
        ------
        HarnessRefusal
            ``bound_invalid`` for a bound outside its range.
        """
        if not 1 <= bound <= _BLOCK_VALUES:
            raise HarnessRefusal("bound_invalid", "a bound is a whole number from 1 to 2**256")
        accepted = _BLOCK_VALUES - _BLOCK_VALUES % bound
        while (value := int.from_bytes(self.block())) >= accepted:
            pass
        return value % bound

    def fraction(self) -> float:
        """Return a number from 0 up to, and without, 1.

        Returns
        -------
        float
            The first 53 bits of the next block, divided by 2 to the power of 53.
        """
        return float(int.from_bytes(self.block()) >> 203) / (1 << 53)

    def shuffled[Item](self, items: Iterable[Item]) -> list[Item]:
        """Return the items in a random order; every order is equally likely.

        From the last place down to the second, the item there changes places with the one at
        :meth:`below` of the number of places that are left.

        Parameters
        ----------
        items : Iterable[Item]
            The items, whose order matters for the result.

        Returns
        -------
        list[Item]
            A new list.
        """
        order = list(items)
        for left in range(len(order), 1, -1):
            other = self.below(left)
            order[left - 1], order[other] = order[other], order[left - 1]
        return order


class Randomness:
    """The streams of one released secret.

    Parameters
    ----------
    frame_sha256 : str
        The digest of the frame for which the secret was released.
    secret : bytes
        The secret.
    """

    def __init__(self, frame_sha256: str, secret: bytes) -> None:
        self._frame = bytes.fromhex(frame_sha256)
        self._secret = secret
        self._taken: set[str] = set()

    def stream(self, name: str) -> Stream:
        """Return the stream of a name, once.

        Parameters
        ----------
        name : str
            What the numbers are for: 1 to 128 letters, digits and the characters ``._/@:-``,
            beginning with a letter or a digit.

        Returns
        -------
        Stream
            The stream, from its beginning.

        Raises
        ------
        HarnessRefusal
            ``name_invalid`` for a name of another form, and ``stream_already_taken`` for a second
            request, which would repeat the numbers of the first.
        """
        if NAME.fullmatch(name) is None:
            raise HarnessRefusal("name_invalid", "the name of a stream has another form")
        if name in self._taken:
            raise HarnessRefusal("stream_already_taken", "every use of randomness has its own name")
        self._taken.add(name)
        label = b"probantia-experiments stream 1\0" + self._frame + name.encode()
        return Stream(hmac.digest(self._secret, label, "sha256"))


def open_release(path: Path, frame: SealedFrame) -> Randomness:
    """Return the randomness of a frame from the release of its secret.

    Parameters
    ----------
    path : Path
        The release that :func:`probantia_experiments.common.custody.release_secret` wrote.
    frame : SealedFrame
        The frame that the experiment runs under.

    Returns
    -------
    Randomness
        The streams of the secret.

    Raises
    ------
    HarnessRefusal
        ``randomness_not_declared`` when the frame holds no commitment,
        ``release_for_another_frame`` when the release names another digest,
        ``secret_not_committed`` when the secret does not match the commitment, and the refusals of
        a file that is no release.
    """
    if frame.commitment is None:
        raise HarnessRefusal("randomness_not_declared", "the frame declares no randomness")
    form, digest, secret = members(
        parse_document(read_file(path, "the release"), "the release"),
        "the release",
        "format",
        "frame_sha256",
        "secret",
    )
    matching(form, "format", _FORMAT)
    if matching(digest, "frame_sha256", HEX64) != frame.sha256:
        raise HarnessRefusal("release_for_another_frame", "the secret was released for another one")
    revealed = bytes.fromhex(matching(secret, "secret", HEX64))
    committed = commitment_sha256(frame.experiment, frame.commitment.custodian, revealed)
    if committed != frame.commitment.sha256:
        raise HarnessRefusal("secret_not_committed", "the secret does not match the commitment")
    return Randomness(frame.sha256, revealed)
