# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — documents of cohorts for tests
"""State sound cohort documents, and the forms that no reader may accept.

Every document is written out here and nothing is taken from the package. The tests of the command
and those of the JSON Schema use the same lists, so that the two cannot drift apart without a test
that says so.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from copy import deepcopy
from typing import Any

ALTERNATIVES = ("constant", "trend", "last_value")
ARMS = ("short", "long")
RULE: dict[str, Any] = {
    "unit": "bits_per_question",
    "margin": "0.03",
    "alpha": "0.05",
    "interval_level": "0.95",
    "maximum_width": "0.2",
    "minimum_epochs": 3,
    "minimum_eligible_blocks": 1,
    "alternatives": [*ALTERNATIVES],
    "arms": [*ARMS],
}


def encode(document: object) -> bytes:
    """Return a document as the bytes of a file."""
    return json.dumps(document, ensure_ascii=False).encode("utf-8")


def eligible(
    name: str,
    *arms: str,
    samples: Sequence[int] | None = None,
    apart: Mapping[str, str] | None = None,
) -> Any:
    """Return an eligible block with one value per arm, the same for every alternative not set apart."""
    other = apart or {}
    values = {
        alternative: dict(
            zip(ARMS, [other[alternative]] * 2 if alternative in other else arms, strict=True)
        )
        for alternative in ALTERNATIVES
    }
    return {
        "block_id": name,
        "excluded_for": None,
        "improvements": values,
        "samples": None if samples is None else dict(zip(ARMS, samples, strict=True)),
    }


def excluded(name: str, reason: str = "reading_failed") -> Any:
    """Return a block that does not count."""
    return {"block_id": name, "excluded_for": reason, "improvements": None, "samples": None}


def cohort(epochs: Sequence[Sequence[Any]], *, complete: bool = True, **rule: Any) -> Any:
    """Return a cohort whose epochs hold the given blocks, under the rule with some changes."""
    return deepcopy(
        {
            "schema_id": "probantia_experiments.improvement_cohort.v1",
            "registration_sha256": "1" * 64,
            "planning_sha256": "2" * 64,
            "enrolment_complete": complete,
            "rule": {**RULE, **rule},
            "epochs": [
                {"epoch_id": f"epoch-{at}", "blocks": [*blocks]}
                for at, blocks in enumerate(epochs, start=1)
            ],
        }
    )


def of_values(*values: str, **rule: Any) -> Any:
    """Return a cohort of epochs with one block each, whose every value is the one given."""
    return cohort([[eligible("block-1", value, value)] for value in values], **rule)


#: Two blocks in an epoch, one of them excluded, arms and alternatives that differ, and samples.
SOUND: Any = cohort(
    [
        [
            eligible("block-1", "0.08", "0.12", samples=(100, 300)),
            eligible("block-2", "0.14", "0.10", samples=(100, 100), apart={"last_value": "0.082"}),
            excluded("block-3"),
        ],
        [eligible("block-1", "0.140", "-0.02", samples=(240, 80))],
        [eligible("block-1", "0.104", "0.116", samples=(1, 1), apart={"trend": "0.2"})],
        [excluded("block-1", "lost"), excluded("block-2")],
    ]
)

#: Where a member lies and what stands there instead; ``...`` takes the member away.
type Change = Mapping[tuple[str | int, ...], Any]


def changed(document: Any, change: Change) -> Any:
    """Return a copy of a document with some members replaced, added or taken away."""
    copied = deepcopy(document)
    for path, value in change.items():
        place = copied
        for part in path[:-1]:
            place = place[part]
        if value is ...:
            del place[path[-1]]
        else:
            place[path[-1]] = value
    return copied


FIRST = ("epochs", 0, "blocks", 0)
NO_NUMBERS = ["", " 1", "+1", ".5", "1.", "01", "1e-3", "NaN", "Infinity", "٣", "1\n", "-", "0x1"]
NO_WORDS = ["", "A", "1a", "a-b", "a b", "a\n", "a" * 65, "é"]
NO_NAMES = ["", "-a", ".a", "a/b", "a b", "a\n", "a" * 65, "é"]
#: More arms than a rule may name, with the two of the sound document among them.
MANY_ARMS = [*ARMS, *(f"arm_{at}" for at in range(63))]
NO_DIGESTS = ["", "a" * 63, "a" * 65, "A" * 64, "g" * 64, "a" * 64 + "\n"]


def _each(
    path: tuple[str | int, ...], values: Sequence[Any], code: str
) -> list[tuple[Change, str]]:
    return [({path: value}, code) for value in values]


#: Changes of the sound document that break the form, with the code of their refusal.
BROKEN: list[tuple[Change, str]] = [
    *_each(("schema_id",), ["probantia_experiments.improvement_cohort.v2", ""], "invalid_value"),
    *_each(("registration_sha256",), NO_DIGESTS, "invalid_value"),
    *_each(("planning_sha256",), NO_DIGESTS, "invalid_value"),
    *_each(("enrolment_complete",), [None, 1, "true"], "wrong_type"),
    *_each(("rule",), [None, [], "rule"], "wrong_type"),
    *_each(("epochs",), [None, {}, "epochs"], "wrong_type"),
    *_each(("rule", "unit"), NO_WORDS, "invalid_value"),
    *_each(("rule", "margin"), [*NO_NUMBERS, "0", "0.0", "-0.03"], "invalid_value"),
    *_each(("rule", "maximum_width"), [*NO_NUMBERS, "0", "0.00", "-1"], "invalid_value"),
    *_each(("rule", "alpha"), [*NO_NUMBERS, "0", "0.0", "0.5", "0.50", "1"], "invalid_value"),
    *_each(("rule", "alpha"), ["0." + "0" * 12 + "1", "0.05\n"], "invalid_value"),
    *_each(("rule", "interval_level"), [*NO_NUMBERS, "0.0", "1", "1.0"], "invalid_value"),
    *_each(("rule", "interval_level"), ["0." + "9" * 13, "0.95\n"], "invalid_value"),
    *_each(("rule", "margin"), [2, None], "wrong_type"),
    *_each(("rule", "minimum_epochs"), [1, 0, -3], "invalid_value"),
    *_each(("rule", "minimum_epochs"), [True, "3", None], "wrong_type"),
    *_each(("rule", "minimum_epochs"), [2**53], "integer_out_of_range"),
    *_each(("rule", "minimum_eligible_blocks"), [0, -1], "invalid_value"),
    *_each(("rule", "minimum_eligible_blocks"), [True, "1", None], "wrong_type"),
    *_each(("rule", "minimum_eligible_blocks"), [2**53], "integer_out_of_range"),
    *_each(("rule", "alternatives"), [[], ["a"], ["a", "b"]], "invalid_value"),
    *_each(("rule", "alternatives"), [None, "constant", {}], "wrong_type"),
    *_each(("rule", "alternatives"), [["a", "b", "c", "d"]], "too_many_members"),
    *_each(("rule", "alternatives"), [["a", "b", "a"]], "duplicate_name"),
    *_each(("rule", "alternatives", 0), NO_WORDS, "invalid_value"),
    *_each(("rule", "alternatives", 0), [None, 1], "wrong_type"),
    *_each(("rule", "arms"), [[]], "invalid_value"),
    *_each(("rule", "arms"), [None, "short", {}], "wrong_type"),
    *_each(("rule", "arms", 0), NO_WORDS, "invalid_value"),
    *_each(("rule", "arms"), [["a", "b", "a"]], "duplicate_name"),
    *_each(("rule", "arms"), [MANY_ARMS], "too_many_members"),
    *_each(("epochs", 0), [None, [], "epoch"], "wrong_type"),
    *_each(("epochs", 0, "epoch_id"), NO_NAMES, "invalid_value"),
    *_each(("epochs", 0, "blocks"), [None, {}], "wrong_type"),
    *_each(FIRST, [None, []], "wrong_type"),
    *_each((*FIRST, "block_id"), NO_NAMES, "invalid_value"),
    *_each((*FIRST, "excluded_for"), [False, 0], "wrong_type"),
    *_each((*FIRST, "improvements"), [None, [], "0.1"], "wrong_type"),
    *_each((*FIRST, "improvements", "constant"), [None, "0.1"], "wrong_type"),
    *_each((*FIRST, "improvements", "constant"), [{}], "missing_field"),
    *_each(
        (*FIRST, "improvements", "constant"), [dict.fromkeys(MANY_ARMS, "0.1")], "unexpected_field"
    ),
    *_each((*FIRST, "improvements", "constant", "Short"), ["0.1"], "unexpected_field"),
    *_each((*FIRST, "improvements", "other"), [dict.fromkeys(ARMS, "0.1")], "unexpected_field"),
    (
        {
            (*FIRST, "improvements", "trend"): ...,
            (*FIRST, "improvements", "Trend"): dict.fromkeys(ARMS, "0.1"),
        },
        "missing_field",
    ),
    *_each((*FIRST, "improvements", "constant", "short"), NO_NUMBERS, "invalid_value"),
    *_each((*FIRST, "improvements", "constant", "short"), [None, 1], "wrong_type"),
    *_each(
        (*FIRST, "improvements", "constant", "short"),
        ["1" * 16, "0." + "1" * 41],
        "invalid_value",
    ),
    *_each((*FIRST, "samples"), [[], 100], "wrong_type"),
    *_each((*FIRST, "samples"), [{}], "missing_field"),
    *_each((*FIRST, "samples"), [dict.fromkeys(MANY_ARMS, 5)], "unexpected_field"),
    *_each((*FIRST, "samples", "Short"), [5], "unexpected_field"),
    *_each((*FIRST, "samples", "short"), [0, -1], "invalid_value"),
    *_each((*FIRST, "samples", "short"), [2**53], "integer_out_of_range"),
    *_each((*FIRST, "samples", "short"), ["100", None, True], "wrong_type"),
    *_each((*FIRST, "excluded_for"), ["lost"], "values_of_excluded_block"),
    ({(*FIRST, "excluded_for"): "lost", (*FIRST, "samples"): None}, "values_of_excluded_block"),
    (
        {(*FIRST, "excluded_for"): "lost", (*FIRST, "improvements"): None},
        "values_of_excluded_block",
    ),
    *_each(("epochs", 3, "blocks", 0, "excluded_for"), NO_WORDS, "invalid_value"),
]
#: What only the reader sees, because it compares members of the document with each other.
BEYOND: list[tuple[Change, str]] = [
    ({("epochs", 1, "epoch_id"): "epoch-1"}, "duplicate_name"),
    ({("epochs", 0, "blocks", 2, "block_id"): "block-1"}, "duplicate_name"),
    ({("rule", "alternatives", 0): "other"}, "missing_field"),
    ({("rule", "arms", 0): "other"}, "missing_field"),
    ({("rule", "arms"): [*ARMS, "other"]}, "missing_field"),
    ({("rule", "arms"): ["short"]}, "unexpected_field"),
    ({(*FIRST, "improvements", "trend", "other"): "0.1"}, "unexpected_field"),
    ({(*FIRST, "samples", "other"): 5}, "unexpected_field"),
    ({(*FIRST, "samples", "long"): ...}, "missing_field"),
]
#: Changes that leave the document sound.
ACCEPTED: list[Change] = [
    {},
    {("enrolment_complete",): False},
    {("epochs",): []},
    {("epochs", 0, "blocks"): []},
    {("epochs", 0, "epoch_id"): "A.b_c-9" + "x" * 57},
    {(*FIRST, "samples"): None},
    {(*FIRST, "samples", "short"): 2**53 - 1},
    {(*FIRST, "improvements", "constant", "short"): "-" + "9" * 15 + "." + "9" * 40},
    {(*FIRST, "improvements", "constant", "short"): "-0.0"},
    {("rule", "margin"): "0.030", ("rule", "maximum_width"): "12"},
    {("rule", "margin"): "0." + "0" * 39 + "1", ("rule", "unit"): "a" * 64},
    {("rule", "alpha"): "0." + "0" * 11 + "1", ("rule", "interval_level"): "0." + "9" * 12},
    {("rule", "alpha"): "0.4" + "9" * 11, ("rule", "interval_level"): "0." + "0" * 11 + "1"},
    {("rule", "minimum_epochs"): 2**53 - 1, ("rule", "minimum_eligible_blocks"): 2},
]
