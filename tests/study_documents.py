# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — synthetic plans of a study, and results that depart from them
"""State a sound plan with results that hold against it, and every way in which either breaks.

The documents are written out here and nothing is taken from the package, except the digest of the
installed scorer, which only the installed scorer can have. No study has run: every value and every
name is made up for the tests.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from improvement_documents import (
    NO_DIGESTS,
    NO_NAMES,
    NO_WORDS,
    RULE,
    Change,
    cohort,
    eligible,
    excluded,
)

EARLIER = "e" * 64
#: What each reason for leaving a block out means for the counts.
EXCLUSIONS = {
    "reading_failed": "missing",
    "no_forecast": "abstained",
    "warming_up": "excluded",
}
#: The planned blocks by epoch. The last epoch has fewer blocks than the others.
PLANNED = {
    "epoch-1": ("block-1", "block-2", "block-3"),
    "epoch-2": ("block-1", "block-2", "block-3"),
    "epoch-3": ("block-1", "block-2", "block-3"),
    "epoch-4": ("block-1", "block-2"),
}


def plan(scorer: str, planned: Mapping[str, Sequence[str]] | None = None, **rule: Any) -> Any:
    """Return the plan of a study that names the given scorer."""
    epochs = PLANNED if planned is None else planned
    return {
        "schema_id": "probantia_experiments.improvement_plan.v1",
        "name": "synthetic-study",
        "earlier_freeze_sha256s": [EARLIER],
        "registration_sha256": "1" * 64,
        "planning_sha256": "2" * 64,
        "scorer_sha256": scorer,
        "rule": {**RULE, "minimum_eligible_blocks": 2, **rule},
        "epochs": [
            {"epoch_id": name, "block_ids": [*block_ids]} for name, block_ids in epochs.items()
        ],
        "exclusions": [{"reason": word, "state": state} for word, state in EXCLUSIONS.items()],
    }


#: Results of the plan: every reason occurs, one block has no improvement at all, and the last epoch
#: has too few eligible blocks to count.
RESULTS: Any = cohort(
    [
        [
            excluded("block-1", "warming_up"),
            eligible("block-2", "0.10", "0.12"),
            eligible("block-3", "0.11", "0.13", apart={"trend": "0.09"}),
        ],
        [
            eligible("block-1", "0.12", "0.10"),
            excluded("block-2", "no_forecast"),
            eligible("block-3", "0.14", "0.12"),
        ],
        [
            eligible("block-1", "0", "0"),
            eligible("block-2", "0.21", "0.23"),
            eligible("block-3", "0.13", "0.11"),
        ],
        [excluded("block-1", "reading_failed"), eligible("block-2", "0.12", "0.12")],
    ],
    minimum_eligible_blocks=2,
)

#: Changes of the results by the first ground that refuses them, in the order of the grounds. The
#: first change of every ground leaves the places of the others alone, so that any two can meet.
DEPARTURES: dict[str, list[Change]] = {
    "cohort_refused": [
        {("schema_id",): "probantia_experiments.improvement_cohort.v2"},
        {("epochs", 0, "blocks", 1, "improvements", "trend", "short"): "high"},
        {("epochs", 1, "epoch_id"): "epoch-1"},
    ],
    "another_registration": [
        {("registration_sha256",): "3" * 64},
        {("planning_sha256",): "3" * 64},
        {("registration_sha256",): "2" * 64, ("planning_sha256",): "1" * 64},
    ],
    "another_rule": [
        {("rule", "margin"): "0.02"},
        {("rule", "margin"): "0.030"},
        {("rule", "unit"): "nats_per_question"},
        {("rule", "minimum_epochs"): 2},
        {("rule", "alternatives"): ["trend", "constant", "last_value"]},
    ],
    "unplanned_unit": [
        {("epochs", 1, "epoch_id"): "epoch-5"},
        {("epochs", 1, "blocks", 2, "block_id"): "block-4"},
        {("epochs", 3, "blocks"): [excluded(f"block-{at}", "warming_up") for at in (1, 2, 3)]},
    ],
    "unaccounted_unit": [
        {("epochs", 3, "blocks"): [eligible("block-2", "0.12", "0.12")]},
        {("epochs", 3, "blocks"): []},
    ],
    "another_order": [
        {
            ("epochs", 2, "blocks", 0, "block_id"): "block-2",
            ("epochs", 2, "blocks", 1, "block_id"): "block-1",
        },
        {("epochs", 0, "epoch_id"): "epoch-2", ("epochs", 1, "epoch_id"): "epoch-1"},
    ],
    "misstated_enrolment": [
        {("enrolment_complete",): False},
        {("epochs", 3): ...},
    ],
    "unknown_exclusion": [
        {("epochs", 0, "blocks", 0, "excluded_for"): "unwelcome_value"},
        {("epochs", 3, "blocks", 0, "excluded_for"): "missing"},
    ],
}


def _each(
    path: tuple[str | int, ...], values: Sequence[Any], code: str
) -> list[tuple[Change, str]]:
    return [({path: value}, code) for value in values]


#: Changes of the plan that break the form, with the code of their refusal.
BROKEN_PLANS: list[tuple[Change, str]] = [
    *_each(("schema_id",), ["probantia_experiments.improvement_plan.v2", ""], "invalid_value"),
    *_each(("name",), NO_NAMES, "invalid_value"),
    *_each(("name",), [None, 1], "wrong_type"),
    *_each(("registration_sha256",), NO_DIGESTS, "invalid_value"),
    *_each(("planning_sha256",), NO_DIGESTS, "invalid_value"),
    *_each(("scorer_sha256",), NO_DIGESTS, "invalid_value"),
    *_each(("earlier_freeze_sha256s",), [None, {}, EARLIER], "wrong_type"),
    *_each(("earlier_freeze_sha256s", 0), NO_DIGESTS, "invalid_value"),
    *_each(("earlier_freeze_sha256s", 0), [None, 1], "wrong_type"),
    *_each(("earlier_freeze_sha256s",), [[EARLIER, EARLIER]], "duplicate_name"),
    *_each(("earlier_freeze_sha256s",), [[f"{at:064x}" for at in range(65)]], "too_many_members"),
    *_each(("rule",), [None, [], "rule"], "wrong_type"),
    *_each(("rule", "margin"), ["0", "-0.03"], "invalid_value"),
    *_each(("rule", "arms"), [[]], "invalid_value"),
    *_each(("epochs",), [None, {}, "epochs"], "wrong_type"),
    *_each(("epochs",), [[]], "invalid_value"),
    *_each(("epochs", 0), [None, [], "epoch"], "wrong_type"),
    *_each(("epochs", 0, "epoch_id"), NO_NAMES, "invalid_value"),
    *_each(("epochs", 0, "block_ids"), [None, {}, "block"], "wrong_type"),
    *_each(("epochs", 0, "block_ids"), [[]], "invalid_value"),
    *_each(("epochs", 0, "block_ids", 0), NO_NAMES, "invalid_value"),
    *_each(("epochs", 0, "block_ids", 0), [None, 1], "wrong_type"),
    *_each(("epochs", 0, "block_ids"), [["a", "b", "a"]], "duplicate_name"),
    *_each(("epochs", 0, "block_ids"), [[f"b{at}" for at in range(1001)]], "too_many_members"),
    *_each(("exclusions",), [None, {}, "lost"], "wrong_type"),
    *_each(("exclusions", 0), [None, [], "lost"], "wrong_type"),
    *_each(("exclusions", 0, "reason"), NO_WORDS, "invalid_value"),
    *_each(("exclusions", 0, "reason"), [None, 1], "wrong_type"),
    *_each(
        ("exclusions", 0, "state"),
        ["scored", "", "Missing", "missing\n", "excluded|missing"],
        "invalid_value",
    ),
    *_each(("exclusions", 0, "state"), [None, 1], "wrong_type"),
    *_each(
        ("exclusions",),
        [[{"reason": f"reason_{at}", "state": "missing"} for at in range(65)]],
        "too_many_members",
    ),
]
#: What only the reader sees, because it compares members with each other or adds them up.
PLANS_BEYOND: list[tuple[Change, str]] = [
    ({("epochs", 1, "epoch_id"): "epoch-1"}, "duplicate_name"),
    ({("exclusions", 1, "reason"): "reading_failed"}, "duplicate_name"),
    ({("rule", "minimum_epochs"): 5}, "invalid_value"),
    ({("rule", "minimum_eligible_blocks"): 4}, "invalid_value"),
    ({("rule", "minimum_epochs"): 4, ("rule", "minimum_eligible_blocks"): 3}, "invalid_value"),
]
#: Changes that leave the plan sound.
ACCEPTED_PLANS: list[Change] = [
    {},
    {("earlier_freeze_sha256s",): []},
    {("earlier_freeze_sha256s",): [f"{at:064x}" for at in range(64)]},
    {("name",): "A.b_c-9" + "x" * 57},
    {("exclusions",): []},
    {("exclusions",): [{"reason": f"reason_{at}", "state": "missing"} for at in range(64)]},
    {("rule", "minimum_epochs"): 4},
    {("rule", "minimum_eligible_blocks"): 3},
    {("epochs", 0, "block_ids"): [f"b{at}" for at in range(1000)]},
]
