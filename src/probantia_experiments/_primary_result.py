# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — the primary result of a cohort
"""Compute the bound, the interval width and the outcome of a cohort, with epochs as the unit.

Sums, means and sums of squares are exact. Only the square root and the quantile are rounded, in
decimal arithmetic of eighty digits, and then once more to the binary64 number next to the result.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction

from probantia_experiments._cohort_form import Cohort, Epoch, Rule
from probantia_experiments._strict_json import JsonValue, canonical_sha256
from probantia_experiments._student_t import CONTEXT, to_decimal, upper_quantile

#: The six outcomes. The first that applies is the outcome of the cohort; the last always applies.
PRECEDENCE = (
    "incomplete_enrolment",
    "insufficient_support",
    "practically_established",
    "insufficient_precision",
    "detected_below_margin",
    "not_detected",
)
_BAND = Fraction(1, 10**12)
_DISPLAY_DIGITS = 12


@dataclass(frozen=True, slots=True)
class Component:
    """The numbers of one alternative and how they lie to the thresholds."""

    numbers: dict[str, float]
    relations: dict[str, str]

    def stated(self) -> dict[str, JsonValue]:
        """Return the component as the record states it: shortest exact texts and copies to read."""
        return {
            **{name: repr(number) for name, number in self.numbers.items()},
            "display": {name: _display(number) for name, number in self.numbers.items()},
            "relations": {**self.relations},
        }


def mean(values: Sequence[Fraction]) -> Fraction:
    """Return the exact equal mean."""
    return sum(values, Fraction(0)) / len(values)


def squared_deviations(values: Sequence[Fraction], centre: Fraction) -> Fraction:
    """Return the exact sum of the squared distances from a centre."""
    return sum(((value - centre) ** 2 for value in values), Fraction(0))


def included_epochs(cohort: Cohort) -> list[Epoch]:
    """Return the epochs with enough eligible blocks."""
    needed = cohort.rule.minimum_eligible_blocks
    return [epoch for epoch in cohort.epochs if len(epoch.eligible) >= needed]


def block_means(epoch: Epoch, alternative: str) -> list[Fraction]:
    """Return the equal mean over the arms of every eligible block."""
    return [mean(block.values[alternative]) for block in epoch.eligible]


def epoch_means(epochs: Sequence[Epoch], alternative: str) -> list[Fraction]:
    """Return the equal mean over the eligible blocks of every epoch."""
    return [mean(block_means(epoch, alternative)) for epoch in epochs]


def _display(value: float) -> str:
    with localcontext(CONTEXT, prec=_DISPLAY_DIGITS):
        return format((+Decimal(repr(value))).normalize(), "f")


def _relation(value: float, threshold: Fraction) -> str:
    """Compare a stored number with a threshold; the band around the threshold counts as within."""
    band = _BAND * max(Fraction(1), threshold)
    distance = Fraction(value) - threshold
    if distance < -band:
        return "below"
    return "above" if distance > band else "within"


def _component(
    values: Sequence[Fraction], quantiles: tuple[Decimal, Decimal], rule: Rule
) -> Component:
    count, centre = len(values), mean(values)
    variance = squared_deviations(values, centre) / (count - 1)
    with localcontext(CONTEXT):
        deviation = float(to_decimal(variance).sqrt())
        error = to_decimal(variance / count).sqrt()
        lower = float(to_decimal(centre) - quantiles[0] * error)
        width = float(2 * quantiles[1] * error)
    return Component(
        numbers={"mean": float(centre), "sd": deviation, "lower_bound": lower, "width": width},
        relations={
            "lower_bound_to_margin": _relation(lower, rule.margin),
            "lower_bound_to_zero": _relation(lower, Fraction(0)),
            "width_to_maximum": _relation(width, rule.maximum_width),
        },
    )


def _components(rule: Rule, epochs: Sequence[Epoch]) -> dict[str, Component]:
    """Return a component for every alternative, and none where one epoch shows no spread."""
    freedom = len(epochs) - 1
    if freedom < 1:
        return {}
    quantiles = (
        upper_quantile(rule.alpha, freedom),
        upper_quantile((1 - rule.interval_level) / 2, freedom),
    )
    return {
        name: _component(epoch_means(epochs, name), quantiles, rule) for name in rule.alternatives
    }


def _above(components: dict[str, Component], relation: str) -> list[bool]:
    return [component.relations[relation] == "above" for component in components.values()]


def _conditions(
    cohort: Cohort, count: int, components: dict[str, Component]
) -> dict[str, bool | None]:
    """Return every condition of the rule in the order of the outcomes that they lead to."""
    return {
        "enrolment_incomplete": not cohort.enrolment_complete,
        "support_below_minimum": count < cohort.rule.minimum_epochs,
        "every_lower_bound_above_margin": (
            all(_above(components, "lower_bound_to_margin")) if components else None
        ),
        "failed_precision": any(_above(components, "width_to_maximum")) if components else None,
        "every_lower_bound_above_zero": (
            all(_above(components, "lower_bound_to_zero")) if components else None
        ),
    }


def _outcome(conditions: dict[str, bool | None]) -> str:
    """Return the first outcome whose condition holds, and the last one when none does."""
    led = zip(PRECEDENCE, conditions.values(), strict=False)
    return next((outcome for outcome, holds in led if holds), PRECEDENCE[-1])


def _counts(cohort: Cohort, included: Sequence[Epoch]) -> dict[str, JsonValue]:
    """Return the denominators; blocks of an epoch that is left out are eligible, not included."""
    return {
        "epochs_enrolled": len(cohort.epochs),
        "epochs_eligible": len(included),
        "blocks_enrolled": sum(len(one.eligible) + len(one.excluded) for one in cohort.epochs),
        "blocks_eligible": sum(len(one.eligible) for one in cohort.epochs),
        "blocks_included": sum(len(one.eligible) for one in included),
    }


def _excluded(cohort: Cohort) -> dict[str, JsonValue]:
    """Name every epoch that is left out and every excluded block with its reason."""
    needed = cohort.rule.minimum_eligible_blocks
    return {
        "epochs": [
            {"epoch_id": epoch.epoch_id, "eligible_blocks": len(epoch.eligible)}
            for epoch in cohort.epochs
            if len(epoch.eligible) < needed
        ],
        "blocks": [
            {"epoch_id": epoch.epoch_id, "block_id": block.block_id, "reason": block.reason}
            for epoch in cohort.epochs
            for block in epoch.excluded
        ],
    }


def primary_result(cohort: Cohort) -> dict[str, JsonValue]:
    """Return the primary result, which alone decides the outcome.

    Parameters
    ----------
    cohort : Cohort
        The cohort with its frozen rule.

    Returns
    -------
    dict[str, JsonValue]
        The bindings, the denominators, the components, every condition and the outcome. Its
        ``projection_sha256`` is the digest of the same result with every component reduced to its
        relations, so that two implementations can compare decisions without comparing last digits.
    """
    included = included_epochs(cohort)
    components = _components(cohort.rule, included)
    conditions = _conditions(cohort, len(included), components)
    result: dict[str, JsonValue] = {
        "estimand": "equal_mean_of_arms_blocks_and_epochs",
        "inference": {
            "unit": "epoch",
            "k": len(included),
            "degrees_of_freedom": len(included) - 1 if components else None,
        },
        "registration_sha256": cohort.registration_sha256,
        "planning_sha256": cohort.planning_sha256,
        "cohort_sha256": cohort.sha256,
        "rule": cohort.stated_rule,
        "counts": _counts(cohort, included),
        "excluded": _excluded(cohort),
        "component_rule": "every_alternative",
        "conditions": {**conditions},
        "precedence": [*PRECEDENCE],
        "outcome": _outcome(conditions),
    }
    relations: dict[str, JsonValue] = {
        name: {**component.relations} for name, component in components.items()
    }
    stated: dict[str, JsonValue] = {name: one.stated() for name, one in components.items()}
    return {
        **result,
        "components": stated or None,
        "projection_sha256": canonical_sha256({**result, "components": relations or None}),
    }
