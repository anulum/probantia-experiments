# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — the document of a cohort
"""Read a cohort of paired improvements: the frozen rule, the epochs, their blocks and values.

A value travels as decimal text and becomes the exact number that the text states. A block either
was excluded, with the reason and without values, or carries one value for every alternative and arm
that the rule names.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from functools import partial

from probantia_experiments._document_form import Members, matching, once
from probantia_experiments._strict_json import JsonValue, canonical_sha256
from probantia_experiments.refusal import DocumentError

COHORT_SCHEMA = "probantia_experiments.improvement_cohort.v1"
#: The test is an intersection over exactly this many alternatives.
ALTERNATIVES = 3
MAX_ARMS = 64
MAX_EPOCHS = MAX_BLOCKS = 1000

_SCHEMA = re.compile(re.escape(COHORT_SCHEMA))
WORD = re.compile(r"[a-z][a-z0-9_]{0,63}")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_VALUE = re.compile(r"-?(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,40})?")
_ABOVE_ZERO = re.compile(r"(?!0(?:\.0*)?$)(?:0|[1-9][0-9]{0,14})(?:\.[0-9]{1,40})?")
_BELOW_ONE = re.compile(r"0\.(?!0*$)[0-9]{1,12}")
_BELOW_HALF = re.compile(r"0\.(?!0*$)[0-4][0-9]{0,11}")


@dataclass(frozen=True, slots=True)
class Rule:
    """The rule of the decision, frozen before the epochs were measured."""

    margin: Fraction
    alpha: Fraction
    interval_level: Fraction
    maximum_width: Fraction
    minimum_epochs: int
    minimum_eligible_blocks: int
    alternatives: tuple[str, ...]
    arms: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EligibleBlock:
    """The values of one block by alternative, and its samples, both in the order of the arms."""

    values: dict[str, tuple[Fraction, ...]]
    samples: tuple[int, ...] | None


@dataclass(frozen=True, slots=True)
class ExcludedBlock:
    """One block that does not count, and why."""

    block_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class Epoch:
    """One enrolled epoch with the names of its blocks in their order, and the blocks by their kind."""

    epoch_id: str
    block_ids: tuple[str, ...]
    eligible: tuple[EligibleBlock, ...]
    excluded: tuple[ExcludedBlock, ...]


@dataclass(frozen=True, slots=True)
class Cohort:
    """One cohort as the document states it, with the digest of the document's canonical form."""

    sha256: str
    registration_sha256: str
    planning_sha256: str
    enrolment_complete: bool
    rule: Rule
    stated_rule: JsonValue
    epochs: tuple[Epoch, ...]


def read_rule(value: JsonValue, where: str) -> Rule:
    """Read the rule, which a cohort and the plan of a study state in the same form."""
    entry = Members(value, where)
    entry.matching("unit", WORD)
    rule = Rule(
        margin=entry.number("margin", _ABOVE_ZERO),
        alpha=entry.number("alpha", _BELOW_HALF),
        interval_level=entry.number("interval_level", _BELOW_ONE),
        maximum_width=entry.number("maximum_width", _ABOVE_ZERO),
        minimum_epochs=entry.count("minimum_epochs", 2),
        minimum_eligible_blocks=entry.count("minimum_eligible_blocks", 1),
        alternatives=entry.names("alternatives", WORD, ALTERNATIVES),
        arms=entry.names("arms", WORD, MAX_ARMS),
    )
    entry.close()
    if len(rule.alternatives) != ALTERNATIVES:
        raise DocumentError("invalid_value", f"{where}.alternatives needs {ALTERNATIVES} names")
    if not rule.arms:
        raise DocumentError("invalid_value", f"{where}.arms needs a name")
    return rule


def _by_arm(rule: Rule, value: JsonValue, where: str) -> tuple[Fraction, ...]:
    entry = Members(value, where)
    found = tuple(entry.number(arm, _VALUE) for arm in rule.arms)
    entry.close()
    return found


def _values(rule: Rule, value: JsonValue, where: str) -> dict[str, tuple[Fraction, ...]]:
    entry = Members(value, where)
    found = {name: _by_arm(rule, *entry.take(name)) for name in rule.alternatives}
    entry.close()
    return found


def _samples(rule: Rule, value: JsonValue, where: str) -> tuple[int, ...]:
    entry = Members(value, where)
    found = tuple(entry.count(arm, 1) for arm in rule.arms)
    entry.close()
    return found


def _word(value: JsonValue, where: str) -> str:
    return matching(value, where, WORD)


def _block(rule: Rule, value: JsonValue, where: str) -> tuple[str, EligibleBlock | ExcludedBlock]:
    entry = Members(value, where)
    block_id = entry.matching("block_id", IDENTIFIER)
    reason = entry.maybe("excluded_for", _word)
    if reason is None:
        block = EligibleBlock(
            values=_values(rule, *entry.take("improvements")),
            samples=entry.maybe("samples", partial(_samples, rule)),
        )
        entry.close()
        return block_id, block
    if entry.take("improvements")[0] is not None or entry.take("samples")[0] is not None:
        raise DocumentError("values_of_excluded_block", f"{where} was excluded and has values")
    entry.close()
    return block_id, ExcludedBlock(block_id, reason)


def _epoch(rule: Rule, value: JsonValue, where: str) -> Epoch:
    entry = Members(value, where)
    epoch_id = entry.matching("epoch_id", IDENTIFIER)
    blocks = [_block(rule, *item) for item in entry.array("blocks", MAX_BLOCKS)]
    entry.close()
    block_ids = tuple(block_id for block_id, _ in blocks)
    once(block_ids, f"{where}.blocks")
    return Epoch(
        epoch_id=epoch_id,
        block_ids=block_ids,
        eligible=tuple(block for _, block in blocks if isinstance(block, EligibleBlock)),
        excluded=tuple(block for _, block in blocks if isinstance(block, ExcludedBlock)),
    )


def read_cohort(value: JsonValue) -> Cohort:
    """Read the document of a cohort and refuse every departure from its form.

    Parameters
    ----------
    value : JsonValue
        The parsed document.

    Returns
    -------
    Cohort
        The cohort with exact numbers.
    """
    entry = Members(value, "the cohort")
    entry.matching("schema_id", _SCHEMA)
    stated_rule, where = entry.take("rule")
    rule = read_rule(stated_rule, where)
    epochs = tuple(_epoch(rule, *item) for item in entry.array("epochs", MAX_EPOCHS))
    once(tuple(epoch.epoch_id for epoch in epochs), "the cohort.epochs")
    cohort = Cohort(
        sha256=canonical_sha256(value),
        registration_sha256=entry.digest("registration_sha256"),
        planning_sha256=entry.digest("planning_sha256"),
        enrolment_complete=entry.flag("enrolment_complete"),
        rule=rule,
        stated_rule=stated_rule,
        epochs=epochs,
    )
    entry.close()
    return cohort
