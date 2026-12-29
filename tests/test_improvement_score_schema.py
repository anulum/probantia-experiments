# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — tests of the schema of a score
"""Break a score at every place and hold the shipped JSON Schema to a refusal."""

from __future__ import annotations

import json
from collections.abc import Iterator
from itertools import product
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from improvement_documents import (
    ACCEPTED,
    BEYOND,
    BROKEN,
    NO_DIGESTS,
    NO_NAMES,
    NO_NUMBERS,
    NO_WORDS,
    SOUND,
    changed,
    cohort,
    encode,
)
from probantia_experiments.improvement import score

SCHEMA: dict[str, Any] = json.loads(
    Path(__file__)
    .resolve()
    .parents[1]
    .joinpath("schemas", "probantia_experiments.improvement_score.v1.schema.json")
    .read_text(encoding="utf-8")
)
VALIDATOR = Draft202012Validator(SCHEMA)
type Place = tuple[str | int, ...]


def _recorded(document: Any) -> dict[str, Any]:
    """Return the score of a cohort as the command prints it."""
    return {
        "schema_id": "probantia_experiments.improvement_score.v1",
        "status": "scored",
        **score(encode(document)),
        "numeric_environment": {"implementation": "CPython", "machine": "", "python": "3.13.1"},
    }


#: A score with every number, and one of a cohort without epochs, where nothing can be computed.
RECORDS = {"computed": _recorded(SOUND), "empty": _recorded(cohort([]))}

_DIGEST = [*NO_DIGESTS, None, 1]
_NUMBER = [*NO_NUMBERS, None, 1]
_RELATION = ["", "beside", None, 1]
_COUNT = [-1, 2**53, None, True, "3"]
_FLAG = [None, 0, "true"]
_FLAG_OR_NONE = [0, "true"]
_TEXT = ["é", "a\n", "a" * 65, None, 1]
#: What may not stand at a place, by the name of the member; the rule has a test of its own.
WRONG: dict[str, list[Any]] = {
    **dict.fromkeys(("cohort_sha256", "planning_sha256", "registration_sha256"), _DIGEST),
    **dict.fromkeys(("primary_sha256", "projection_sha256"), _DIGEST),
    **dict.fromkeys(("mean", "sd", "lower_bound", "width"), _NUMBER),
    **dict.fromkeys(("estimate", "lower", "upper"), _NUMBER),
    **dict.fromkeys(("variance_between_epochs", "variance_within_epochs"), _NUMBER),
    **dict.fromkeys(("lower_bound_to_margin", "lower_bound_to_zero"), _RELATION),
    "width_to_maximum": _RELATION,
    **dict.fromkeys(("epochs_enrolled", "epochs_eligible", "k", "eligible_blocks"), _COUNT),
    **dict.fromkeys(("blocks_enrolled", "blocks_eligible", "blocks_included"), _COUNT),
    **dict.fromkeys(("epochs", "blocks"), _COUNT),
    "degrees_of_freedom": [0, 2**53, True, "3"],
    **dict.fromkeys(("enrolment_incomplete", "support_below_minimum"), _FLAG),
    "negative_variance_cut_to_zero": _FLAG,
    **dict.fromkeys(("every_lower_bound_above_margin", "failed_precision"), _FLAG_OR_NONE),
    "every_lower_bound_above_zero": _FLAG_OR_NONE,
    **dict.fromkeys(("implementation", "machine", "python"), _TEXT),
    **dict.fromkeys(("epoch_id", "block_id"), [*NO_NAMES, None, 1]),
    "reason": [*NO_WORDS, None, 1],
    "schema_id": ["probantia_experiments.improvement_score.v2", None],
    "status": ["described", None],
    "estimand": ["pooled_samples", None],
    "component_rule": ["any_alternative", None],
    "unit": ["block", None],
    "outcome": ["established", None],
    "resamples": [3999, None],
    "seed": [1, None],
    "failure": ["lost", 1],
}
#: The members that may be null instead of the object that they hold.
NULLABLE = {"components", "estimates"}
#: The words with which each secondary estimate can fail.
FAILURES = {
    "epoch_bootstrap": {"insufficient_support"},
    "epoch_random_effects": {"insufficient_support", "one_block_per_epoch"},
    "pooled_samples": {"no_eligible_block", "sample_counts_not_supplied"},
}


def _all_places(value: Any, path: Place = ()) -> Iterator[tuple[Place, Any]]:
    """Return every place of a record with its value."""
    yield path, value
    if isinstance(value, dict):
        for name, inner in value.items():
            yield from _all_places(inner, (*path, name))
    if isinstance(value, list):
        for at, inner in enumerate(value):
            yield from _all_places(inner, (*path, at))


def _places(record: Any) -> Iterator[tuple[Place, Any]]:
    """Return every place of a record with its value, without the rule and the fixed order."""
    for path, value in _all_places(record):
        if path[:2] not in {("primary", "rule"), ("primary", "precedence")}:
            yield path, value


@pytest.mark.parametrize("kind", RECORDS)
def test_every_object_is_complete_and_closed(kind: str) -> None:
    """Refuse a record that lacks one member anywhere or has one more."""
    record = RECORDS[kind]
    objects = [(path, value) for path, value in _all_places(record) if isinstance(value, dict)]
    assert len(objects) > (25 if kind == "computed" else 10)
    for path, value in objects:
        assert not VALIDATOR.is_valid(changed(record, {(*path, "further"): 1})), path
        for name in value:
            assert not VALIDATOR.is_valid(changed(record, {(*path, name): ...})), (path, name)


@pytest.mark.parametrize("kind", RECORDS)
def test_the_schema_refuses_a_wrong_value_at_every_place(kind: str) -> None:
    """Refuse values of another type, form or range wherever a score has a value."""
    record = RECORDS[kind]
    assert VALIDATOR.is_valid(record)
    seen = set()
    for path, value in _places(record):
        if not path:
            wrong: list[Any] = []
        elif isinstance(value, (dict, list)) or path[-1] in NULLABLE:
            wrong = ["text", 1, {} if isinstance(value, list) else []]
            wrong += [] if path[-1] in NULLABLE else [None]
        else:
            seen.add(path[-1])
            wrong = WRONG[str(path[-1])]
        for other in wrong:
            assert not VALIDATOR.is_valid(changed(record, {path: other})), (path, other)
    assert kind == "empty" or seen == WRONG.keys()
    for other in (None, [], "text", 1):
        assert not VALIDATOR.is_valid(other)


def test_what_is_only_shown_has_no_exponent() -> None:
    """Refuse the notation in the display that an exact number may have."""
    record, component = RECORDS["computed"], ("primary", "components", "trend")
    for name in ("mean", "sd", "lower_bound", "width"):
        assert VALIDATOR.is_valid(changed(record, {(*component, name): "-1.5e-05"}))
        assert not VALIDATOR.is_valid(changed(record, {(*component, "display", name): "1e-05"}))


def test_the_rule_of_a_score_has_the_form_that_its_cohort_has() -> None:
    """Refuse and accept in the rule of a score what a cohort's rule refuses and accepts."""
    refused = [change for change, _ in BROKEN if [path[0] for path in change] == ["rule"]]
    accepted = [
        change
        for change in [*ACCEPTED, *(change for change, _ in BEYOND)]
        if {path[0] for path in change} == {"rule"}
    ]
    assert len(refused) > 90 and len(accepted) > 5
    for changes, sound in ((refused, False), (accepted, True)):
        for change in changes:
            within = {("primary", *path): value for path, value in change.items()}
            assert VALIDATOR.is_valid(changed(RECORDS["computed"], within)) == sound, change


def test_three_alternatives_stand_at_every_place() -> None:
    """Refuse two or four alternatives and one whose name is no word."""
    record = RECORDS["computed"]
    holders: list[Place] = [("primary", "components")]
    holders += [("secondary", method, "estimates") for method in FAILURES]
    for holder in holders:
        found = record
        for part in holder:
            found = found[str(part)]
        third = found["trend"]
        assert VALIDATOR.is_valid(changed(record, {(*holder, "trend"): ..., (*holder, "x"): third}))
        for change in (
            {(*holder, "trend"): ...},
            {(*holder, "further"): third},
            {(*holder, "trend"): ..., (*holder, "A trend"): third},
        ):
            assert not VALIDATOR.is_valid(changed(record, change)), (holder, change)


@pytest.mark.parametrize("method", FAILURES)
def test_a_secondary_estimate_is_complete_or_says_why_not(method: str) -> None:
    """Accept the estimates without a failure or a known failure without them, and nothing else."""
    record = RECORDS["computed"]
    place: Place = ("secondary", method)
    computed = record["secondary"][method]["estimates"]
    words = sorted(set().union(*FAILURES.values()))
    for status, failure, estimates in product(
        ("completed", "failed"), (None, *words), (computed, None)
    ):
        change = {
            (*place, "status"): status,
            (*place, "failure"): failure,
            (*place, "estimates"): estimates,
        }
        complete = status == "completed" and failure is None and estimates is not None
        failed = status == "failed" and failure in FAILURES[method] and estimates is None
        assert VALIDATOR.is_valid(changed(record, change)) == (complete or failed), change


def test_the_order_and_the_lists_have_their_bounds() -> None:
    """Refuse another order of the outcomes and more exclusions than a cohort can have."""
    record = RECORDS["computed"]
    order = record["primary"]["precedence"]
    assert not VALIDATOR.is_valid(changed(record, {("primary", "precedence"): order[::-1]}))
    left_out = {"epoch_id": "epoch-1", "eligible_blocks": 0}
    place = ("primary", "excluded", "epochs")
    assert VALIDATOR.is_valid(changed(record, {place: [left_out] * 1000}))
    assert not VALIDATOR.is_valid(changed(record, {place: [left_out] * 1001}))
    # A thousand epochs of a thousand blocks; a list of that length takes minutes to validate.
    lists = SCHEMA["properties"]["primary"]["properties"]["excluded"]["properties"]
    assert lists["blocks"]["maxItems"] == 1000 * 1000
