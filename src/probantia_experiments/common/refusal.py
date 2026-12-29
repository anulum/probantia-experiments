# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — refusals of the harness
"""Refuse with one of a closed list of codes and an authored sentence."""

from __future__ import annotations

from typing import Literal

__all__ = ["HarnessRefusal", "RefusalCode"]

type RefusalCode = Literal[
    # the frame and every other file
    "file_not_readable",
    "document_not_strict",
    "document_malformed",
    "pin_invalid",
    "frame_not_pinned",
    "plan_changed",
    "custodian_is_author",
    # the isolated step
    "limits_invalid",
    "command_invalid",
    "step_not_startable",
    "proof_not_possible",
    "isolation_not_available",
    "network_not_isolated",
    "processes_not_isolated",
    "sockets_not_refused",
    "isolation_lost",
    # the custody of the secret
    "name_invalid",
    "already_committed",
    "custody_not_usable",
    "commitment_not_in_frame",
    "already_released",
    # the secret and its streams
    "randomness_not_declared",
    "release_missing",
    "release_for_another_frame",
    "secret_not_committed",
    "stream_already_taken",
    "bound_invalid",
]


class HarnessRefusal(Exception):
    """Refusal of the harness, with a stable code.

    Parameters
    ----------
    code : RefusalCode
        One of the closed list of reasons.
    detail : str
        An authored sentence that names the place and repeats nothing of what was received.

    Examples
    --------
    >>> refusal = HarnessRefusal("release_missing", "the frame declares randomness")
    >>> refusal.code
    'release_missing'
    >>> str(refusal)
    'release_missing: the frame declares randomness'
    """

    def __init__(self, code: RefusalCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: RefusalCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"
