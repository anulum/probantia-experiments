# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — the frozen plan of a study
"""Read the plan of a study: what was fixed before the first value was measured.

The plan holds the whole rule of the decision, every planned epoch with its blocks in order, and
every reason for which a block may be left out, with what that reason means for the counts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, Literal

from probantia_experiments._cohort_form import (
    IDENTIFIER,
    MAX_BLOCKS,
    MAX_EPOCHS,
    WORD,
    Rule,
    read_rule,
)
from probantia_experiments._document_form import DIGEST, Members, matching, once
from probantia_experiments._strict_json import JsonValue
from probantia_experiments.refusal import DocumentError

PLAN_SCHEMA = "probantia_experiments.improvement_plan.v1"
#: As many blocks as the document of an answer, which names every one of them, has room for.
MAX_PLANNED_BLOCKS = 20_000
MAX_FREEZES = MAX_EXCLUSIONS = 64

type Unscored = Literal["abstained", "excluded", "missing"]

_SCHEMA = re.compile(re.escape(PLAN_SCHEMA))
_UNSCORED: Final[dict[str, Unscored]] = {
    "abstained": "abstained",
    "excluded": "excluded",
    "missing": "missing",
}
_STATE = re.compile("|".join(_UNSCORED))


@dataclass(frozen=True, slots=True)
class PlannedEpoch:
    """One planned epoch with the names of its blocks in the order of the plan."""

    epoch_id: str
    block_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Plan:
    """The plan of a study as its document states it."""

    name: str
    earlier_freeze_sha256s: tuple[str, ...]
    registration_sha256: str
    planning_sha256: str
    scorer_sha256: str
    rule: Rule
    stated_rule: JsonValue
    epochs: tuple[PlannedEpoch, ...]
    exclusions: dict[str, Unscored]


def _epoch(value: JsonValue, where: str) -> PlannedEpoch:
    entry = Members(value, where)
    epoch = PlannedEpoch(
        epoch_id=entry.matching("epoch_id", IDENTIFIER),
        block_ids=entry.names("block_ids", IDENTIFIER, MAX_BLOCKS),
    )
    entry.close()
    if not epoch.block_ids:
        raise DocumentError("invalid_value", f"{where}.block_ids needs a name")
    return epoch


def _exclusion(value: JsonValue, where: str) -> tuple[str, Unscored]:
    entry = Members(value, where)
    reason = entry.matching("reason", WORD)
    state = _UNSCORED[matching(*entry.take("state"), _STATE)]
    entry.close()
    return reason, state


def _within_reach(rule: Rule, epochs: tuple[PlannedEpoch, ...]) -> bool:
    """Say whether the planned epochs can support a decision at all."""
    large = sum(len(epoch.block_ids) >= rule.minimum_eligible_blocks for epoch in epochs)
    return large >= rule.minimum_epochs


def read_plan(value: JsonValue) -> Plan:
    """Read the document of a plan and refuse every departure from its form.

    Parameters
    ----------
    value : JsonValue
        The parsed document.

    Returns
    -------
    Plan
        The plan with the exact numbers of its rule.

    Raises
    ------
    DocumentError
        For a member that is missing, unknown or of another form, for a name that stands twice, for
        more blocks than an answer can name, and for a plan whose epochs cannot reach the support
        that its own rule asks for.
    """
    entry = Members(value, "the plan")
    entry.matching("schema_id", _SCHEMA)
    stated_rule, where = entry.take("rule")
    rule = read_rule(stated_rule, where)
    epochs = tuple(_epoch(*item) for item in entry.array("epochs", MAX_EPOCHS))
    exclusions = [_exclusion(*item) for item in entry.array("exclusions", MAX_EXCLUSIONS)]
    once(tuple(epoch.epoch_id for epoch in epochs), "the plan.epochs")
    once(tuple(reason for reason, _ in exclusions), "the plan.exclusions")
    plan = Plan(
        name=entry.matching("name", IDENTIFIER),
        earlier_freeze_sha256s=entry.names("earlier_freeze_sha256s", DIGEST, MAX_FREEZES),
        registration_sha256=entry.digest("registration_sha256"),
        planning_sha256=entry.digest("planning_sha256"),
        scorer_sha256=entry.digest("scorer_sha256"),
        rule=rule,
        stated_rule=stated_rule,
        epochs=epochs,
        exclusions=dict(exclusions),
    )
    entry.close()
    if sum(len(epoch.block_ids) for epoch in epochs) > MAX_PLANNED_BLOCKS:
        raise DocumentError("too_many_members", f"the plan has over {MAX_PLANNED_BLOCKS} blocks")
    if not _within_reach(rule, epochs):
        raise DocumentError("invalid_value", "the plan.epochs cannot reach the support of the rule")
    return plan
