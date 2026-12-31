# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — documents of a planted challenge
"""Read the four documents of a planted challenge and refuse every departure from their closed form.

A case is a file, and its name is the SHA-256 of its bytes. The set names the cases in ascending
order, so neither a name nor a place tells what a case is. What it is stands in the key, whose
digest the set holds.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from probantia_experiments._cohort_form import IDENTIFIER, WORD
from probantia_experiments._document_form import DIGEST, Members, matching, once
from probantia_experiments._strict_json import JsonValue
from probantia_experiments.refusal import DocumentError

DRAFT_SCHEMA = "probantia_experiments.planted_challenge_draft.v1"
SET_SCHEMA = "probantia_experiments.planted_challenge_set.v1"
KEY_SCHEMA = "probantia_experiments.planted_challenge_key.v1"
ANSWERS_SCHEMA = "probantia_experiments.planted_challenge_answers.v1"
MAX_CASES = 10_000
MAX_CLASSES = 64

type Answer = Literal["accepted", "refused", "unanswered"]

_ANSWERS: dict[str, Answer] = {
    "accepted": "accepted",
    "refused": "refused",
    "unanswered": "unanswered",
}
_ANSWER = re.compile("|".join(_ANSWERS))
# Four decimals keep the exact numbers small enough for the largest set.
_SHARE = re.compile(r"0\.(?!0*$)[0-9]{1,4}")
_ALPHA = re.compile(r"0\.(?!0*$)[0-4][0-9]{0,3}")


@dataclass(frozen=True, slots=True)
class ChallengeRule:
    """What a check has to show, fixed before it saw a case."""

    alpha: Fraction
    maximum_false_alarms: Fraction
    minimum_noticed: dict[str, Fraction]


@dataclass(frozen=True, slots=True)
class Terms:
    """What the draft and the set of one challenge have in common."""

    name: str
    subject_name: str
    subject_sha256: str
    planter: str
    realiser: str
    rule: ChallengeRule
    stated_rule: JsonValue


@dataclass(frozen=True, slots=True)
class Kind:
    """What a case is: the recipe that made it, and the class of its defect or ``None``."""

    recipe: str
    defect: str | None


@dataclass(frozen=True, slots=True)
class Draft:
    """What a planter wants to seal: the terms and each file by its name in the folder."""

    terms: Terms
    files: dict[str, Kind]


@dataclass(frozen=True, slots=True)
class ChallengeSet:
    """What is handed over before the check answers."""

    terms: Terms
    cases: tuple[str, ...]
    commitment_sha256: str


@dataclass(frozen=True, slots=True)
class Answers:
    """What the check said about each case, and who ran it."""

    set_sha256: str
    runner: str
    answers: dict[str, Answer]


def _rule(value: JsonValue, where: str) -> ChallengeRule:
    entry = Members(value, where)
    classes, place = entry.take("minimum_noticed")
    if not isinstance(classes, dict):
        raise DocumentError("wrong_type", f"{place} must be an object")
    if not 0 < len(classes) <= MAX_CLASSES:
        raise DocumentError("invalid_value", f"{place} needs one to {MAX_CLASSES} classes")
    rule = ChallengeRule(
        alpha=entry.number("alpha", _ALPHA),
        maximum_false_alarms=entry.number("maximum_false_alarms", _SHARE),
        minimum_noticed={
            matching(name, f"a class of {place}", WORD): Fraction(
                matching(share, f"a share of {place}", _SHARE)
            )
            for name, share in classes.items()
        },
    )
    entry.close()
    return rule


def _terms(entry: Members) -> Terms:
    subject = Members(*entry.take("subject"))
    stated_rule, where = entry.take("rule")
    terms = Terms(
        name=entry.matching("name", IDENTIFIER),
        subject_name=subject.matching("name", IDENTIFIER),
        subject_sha256=subject.digest("sha256"),
        planter=entry.matching("planter", IDENTIFIER),
        realiser=entry.matching("realiser", IDENTIFIER),
        rule=_rule(stated_rule, where),
        stated_rule=stated_rule,
    )
    subject.close()
    return terms


def _document(value: JsonValue, where: str, schema: str) -> Members:
    entry = Members(value, where)
    entry.matching("schema_id", re.compile(re.escape(schema)))
    return entry


def _kinds(items: list[tuple[JsonValue, str]], name: str, form: re.Pattern[str]) -> dict[str, Kind]:
    """Read the list that says of each file or case what it is."""
    found: list[tuple[str, Kind]] = []
    for value, where in items:
        one = Members(value, where)
        kind = Kind(
            recipe=one.matching("recipe", IDENTIFIER),
            defect=one.maybe("defect", lambda stated, place: matching(stated, place, WORD)),
        )
        found.append((one.matching(name, form), kind))
        one.close()
    once(tuple(given for given, _ in found), "the list")
    return dict(found)


def read_draft(value: JsonValue) -> Draft:
    """Read what a planter wants to seal."""
    entry = _document(value, "the draft", DRAFT_SCHEMA)
    read = Draft(_terms(entry), _kinds(entry.array("files", MAX_CASES), "file", IDENTIFIER))
    entry.close()
    return read


def read_set(value: JsonValue) -> ChallengeSet:
    """Read the set that is handed over before the check answers."""
    entry = _document(value, "the set", SET_SCHEMA)
    cases = entry.names("cases", DIGEST, MAX_CASES)
    if list(cases) != sorted(cases):
        raise DocumentError("invalid_value", "the set.cases are not in ascending order")
    read = ChallengeSet(_terms(entry), cases, entry.digest("commitment_sha256"))
    entry.close()
    return read


def read_key(value: JsonValue) -> dict[str, Kind]:
    """Read the key: for each case its recipe and the class of its defect."""
    entry = _document(value, "the key", KEY_SCHEMA)
    entry.digest("salt")
    kinds = _kinds(entry.array("cases", MAX_CASES), "sha256", DIGEST)
    entry.close()
    return kinds


def read_answers(value: JsonValue) -> Answers:
    """Read what the check said about each case."""
    entry = _document(value, "the answers", ANSWERS_SCHEMA)
    found: list[tuple[str, Answer]] = []
    for item, where in entry.array("answers", MAX_CASES):
        one = Members(item, where)
        found.append((one.digest("sha256"), _ANSWERS[one.matching("answer", _ANSWER)]))
        one.close()
    once(tuple(case for case, _ in found), "the list")
    read = Answers(entry.digest("set_sha256"), entry.matching("runner", IDENTIFIER), dict(found))
    entry.close()
    return read
