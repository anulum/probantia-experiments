# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — the refusal of a document
"""Refuse a document or a file with one stable code.

Every reader of the package raises :class:`DocumentError`. Its code is one of a closed list; its
detail names the place in the document and never repeats what stands there.
"""

from __future__ import annotations

from typing import Literal

from probantia_experiments._strict_json import StrictJsonCode

__all__ = ["DocumentError"]

type RefusalCode = (
    StrictJsonCode
    | Literal[
        "already_there",
        "another_key",
        "another_scorer",
        "another_set",
        "cases_differ",
        "duplicate_case",
        "duplicate_name",
        "invalid_value",
        "missing_field",
        "not_regular_file",
        "not_single_link",
        "too_few_recipes",
        "too_many_members",
        "unexpected_field",
        "values_of_excluded_block",
        "wrong_type",
    ]
)


class DocumentError(ValueError):
    """Refusal of a document or of a file, with a stable code.

    Parameters
    ----------
    code : RefusalCode
        Stable refusal code.
    detail : str
        Bounded context that names the place, never the refused content.

    Examples
    --------
    >>> error = DocumentError("missing_field", "rule lacks alpha")
    >>> error.code
    'missing_field'
    >>> str(error)
    'missing_field: rule lacks alpha'
    """

    def __init__(self, code: RefusalCode, detail: str) -> None:
        super().__init__(code, detail)
        self.code: RefusalCode = code
        self.detail = detail

    def __str__(self) -> str:
        """Return the code and the detail in one line."""
        return f"{self.code}: {self.detail}"
