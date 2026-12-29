# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — secondary estimates of a cohort
"""Estimate the same improvements in three other ways that never change the outcome.

The three are a bootstrap over whole epochs, a one-way random effects analysis with epochs as groups
and the mean pooled over samples. Each names the primary result beside it by its digests, states
its own denominators and fails with a closed word where it cannot be computed. All sums are exact;
every reported number is the binary64 number next to the exact one.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from fractions import Fraction
from itertools import islice
from math import floor, lcm

from probantia_experiments._cohort_form import Cohort, Epoch
from probantia_experiments._primary_result import (
    block_means,
    epoch_means,
    included_epochs,
    mean,
    squared_deviations,
)
from probantia_experiments._strict_json import JsonValue

#: An arbitrary number, fixed so that everybody draws the same resamples.
SEED = 8128
RESAMPLES = 4000
_MASK = 2**64 - 1

type Estimates = dict[str, JsonValue]


class _NotComputableError(Exception):
    """Say in one closed word why an estimate cannot be computed."""


def split_mix(state: int) -> Iterator[int]:
    """Return the endless stream of SplitMix64 for one seed.

    The generator is the public-domain one of Steele, Lea and Flood (OOPSLA 2014,
    doi:10.1145/2660193.2660195); a few lines, so every language can draw the same resamples.
    """
    while True:
        state = (state + 0x9E3779B97F4A7C15) & _MASK
        mixed = ((state ^ (state >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
        mixed = ((mixed ^ (mixed >> 27)) * 0x94D049BB133111EB) & _MASK
        yield mixed ^ (mixed >> 31)


def _text(value: Fraction) -> str:
    return repr(float(value))


def _resampled(values: Sequence[Fraction], draws: Sequence[Sequence[int]]) -> list[Fraction]:
    """Return the sorted means of the resamples, added up as whole numbers."""
    common = lcm(*(value.denominator for value in values))
    whole = [int(value * common) for value in values]
    sums = sorted(sum(whole[at] for at in draw) for draw in draws)
    return [Fraction(total, common * len(values)) for total in sums]


def _bootstrap(cohort: Cohort, epochs: Sequence[Epoch]) -> Estimates:
    """Draw whole epochs with replacement; all alternatives share the draws."""
    count = len(epochs)
    if count < 2:
        raise _NotComputableError("insufficient_support")
    stream = split_mix(SEED)
    draws = [[drawn % count for drawn in islice(stream, count)] for _ in range(RESAMPLES)]
    outside = floor((1 - cohort.rule.interval_level) / 2 * RESAMPLES)
    found: Estimates = {}
    for name in cohort.rule.alternatives:
        values = epoch_means(epochs, name)
        means = _resampled(values, draws)
        found[name] = {
            "estimate": _text(mean(values)),
            "lower": _text(means[outside]),
            "upper": _text(means[RESAMPLES - 1 - outside]),
        }
    return found


def _variances(groups: Sequence[Sequence[Fraction]]) -> tuple[Fraction, Fraction]:
    """Return the variance between and within the groups, the first before it is cut at zero."""
    sizes, centres = [len(group) for group in groups], [mean(group) for group in groups]
    total, freedom = sum(sizes), len(groups) - 1
    within = sum(map(squared_deviations, groups, centres), Fraction(0)) / (total - len(groups))
    overall = sum(map(Fraction.__mul__, centres, map(Fraction, sizes)), Fraction(0)) / total
    between = (
        sum(
            (size * (centre - overall) ** 2 for size, centre in zip(sizes, centres, strict=True)),
            Fraction(0),
        )
        / freedom
    )
    effective = (total - Fraction(sum(size * size for size in sizes), total)) / freedom
    return (between - within) / effective, within


def _random_effects(cohort: Cohort, epochs: Sequence[Epoch]) -> Estimates:
    """Split the variance of the blocks into a part between and a part within the epochs."""
    if len(epochs) < 2:
        raise _NotComputableError("insufficient_support")
    if all(len(epoch.eligible) == 1 for epoch in epochs):
        raise _NotComputableError("one_block_per_epoch")
    found: Estimates = {}
    for name in cohort.rule.alternatives:
        between, within = _variances([block_means(epoch, name) for epoch in epochs])
        found[name] = {
            "estimate": _text(mean(epoch_means(epochs, name))),
            "variance_between_epochs": _text(max(between, Fraction(0))),
            "variance_within_epochs": _text(within),
            "negative_variance_cut_to_zero": between < 0,
        }
    return found


def _pooled_samples(cohort: Cohort, epochs: Sequence[Epoch]) -> Estimates:
    """Weight every arm of every eligible block by its samples."""
    blocks = [block for epoch in epochs for block in epoch.eligible]
    samples = [block.samples for block in blocks if block.samples is not None]
    if not blocks:
        raise _NotComputableError("no_eligible_block")
    if len(samples) != len(blocks):
        raise _NotComputableError("sample_counts_not_supplied")
    total = sum(map(sum, samples))
    return {
        name: {
            "estimate": _text(
                sum(
                    (
                        value * weight
                        for block, weights in zip(blocks, samples, strict=True)
                        for value, weight in zip(block.values[name], weights, strict=True)
                    ),
                    Fraction(0),
                )
                / total
            )
        }
        for name in cohort.rule.alternatives
    }


def _secondary(
    cohort: Cohort,
    epochs: Sequence[Epoch],
    estimate: Callable[[Cohort, Sequence[Epoch]], Estimates],
) -> dict[str, JsonValue]:
    """Return the estimates of one method with their denominators, or why there are none."""
    counts: dict[str, JsonValue] = {
        "epochs": len(epochs),
        "blocks": sum(len(epoch.eligible) for epoch in epochs),
    }
    try:
        estimates = estimate(cohort, epochs)
    except _NotComputableError as error:
        return {**counts, "status": "failed", "failure": str(error), "estimates": None}
    return {**counts, "status": "completed", "failure": None, "estimates": estimates}


def secondary_estimates(cohort: Cohort) -> dict[str, dict[str, JsonValue]]:
    """Return the three secondary estimates of a cohort by method.

    Parameters
    ----------
    cohort : Cohort
        The cohort with its frozen rule.

    Returns
    -------
    dict[str, dict[str, JsonValue]]
        The epoch bootstrap and the random effects over the included epochs, and the pooled mean
        over every eligible block of the cohort, also of an epoch that the primary result leaves
        out.
    """
    included = included_epochs(cohort)
    measured = [epoch for epoch in cohort.epochs if epoch.eligible]
    bootstrap = _secondary(cohort, included, _bootstrap)
    return {
        "epoch_bootstrap": {**bootstrap, "resamples": RESAMPLES, "seed": SEED},
        "epoch_random_effects": _secondary(cohort, included, _random_effects),
        "pooled_samples": _secondary(cohort, measured, _pooled_samples),
    }
