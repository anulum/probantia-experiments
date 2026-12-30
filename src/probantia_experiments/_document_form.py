# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — the closed form of documents
"""Take the members of a closed JSON object by name.

What a reader does not find, what has another type or form, and what is left over are refused, so
every reader states only its fields.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from fractions import Fraction

from probantia_experiments._strict_json import JsonValue
from probantia_experiments.refusal import DocumentError

DIGEST = re.compile(r"[0-9a-f]{64}")


class Members:
    """The members of one closed object, taken by name; :meth:`close` refuses what is left.

    Parameters
    ----------
    value : JsonValue
        The value that must be an object.
    where : str
        The place of the object, for the detail of a refusal.

    Raises
    ------
    DocumentError
        ``wrong_type`` when the value is no object.
    """

    def __init__(self, value: JsonValue, where: str) -> None:
        if not isinstance(value, dict):
            raise DocumentError("wrong_type", f"{where} must be an object")
        self._left = dict(value)
        self._where = where

    def take(self, name: str) -> tuple[JsonValue, str]:
        """Return a member and its place, and refuse its absence."""
        if name not in self._left:
            raise DocumentError("missing_field", f"{self._where} lacks {name}")
        return self._left.pop(name), f"{self._where}.{name}"

    def close(self) -> None:
        """Refuse a member that no reader has taken."""
        if self._left:
            raise DocumentError("unexpected_field", f"{self._where} has an unexpected field")

    def matching(self, name: str, pattern: re.Pattern[str]) -> str:
        """Return a string of the given form."""
        return matching(*self.take(name), pattern)

    def digest(self, name: str) -> str:
        """Return a SHA-256 in lowercase hexadecimal."""
        return self.matching(name, DIGEST)

    def number(self, name: str, pattern: re.Pattern[str]) -> Fraction:
        """Return the exact number that a decimal text of the given form states."""
        return Fraction(self.matching(name, pattern))

    def flag(self, name: str) -> bool:
        """Return a boolean."""
        value, where = self.take(name)
        if not isinstance(value, bool):
            raise DocumentError("wrong_type", f"{where} must be a boolean")
        return value

    def count(self, name: str, minimum: int) -> int:
        """Return an integer that is not below the minimum."""
        value, where = self.take(name)
        if type(value) is not int:
            raise DocumentError("wrong_type", f"{where} must be an integer")
        if value < minimum:
            raise DocumentError("invalid_value", f"{where} is below {minimum}")
        return value

    def array(self, name: str, maximum: int) -> list[tuple[JsonValue, str]]:
        """Return the members of an array with their places, and refuse too many of them."""
        value, where = self.take(name)
        if not isinstance(value, list):
            raise DocumentError("wrong_type", f"{where} must be an array")
        if len(value) > maximum:
            raise DocumentError("too_many_members", f"{where} has more than {maximum} members")
        return [(item, f"{where}[{at}]") for at, item in enumerate(value)]

    def names(self, name: str, pattern: re.Pattern[str], maximum: int) -> tuple[str, ...]:
        """Return an array of different names in the order received."""
        found = tuple(matching(*item, pattern) for item in self.array(name, maximum))
        once(found, f"{self._where}.{name}")
        return found

    def maybe[T](self, name: str, read: Callable[[JsonValue, str], T]) -> T | None:
        """Return ``None`` for a null member and what the reader makes of any other."""
        value, where = self.take(name)
        return None if value is None else read(value, where)


def matching(value: JsonValue, where: str, pattern: re.Pattern[str]) -> str:
    """Return a string of the given form."""
    if not isinstance(value, str):
        raise DocumentError("wrong_type", f"{where} must be a string")
    if pattern.fullmatch(value) is None:
        raise DocumentError("invalid_value", f"{where} has an invalid form")
    return value


def once(names: tuple[str, ...], where: str) -> None:
    """Refuse a list that gives one name twice."""
    if len(set(names)) != len(names):
        raise DocumentError("duplicate_name", f"{where} repeats a name")
