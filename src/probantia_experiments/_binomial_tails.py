# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — binomial tails
"""Give the exact probability of a count that is so high, or so low, among independent trials.

Every number is a fraction of whole numbers, so nothing is rounded and no platform computes another
value.
"""

from __future__ import annotations

from fractions import Fraction


def at_least(count: int, trials: int, share: Fraction) -> Fraction:
    """Return how probable ``count`` or more successes are when each trial has the given share."""
    return _weight(count, trials, share, trials)


def at_most(count: int, trials: int, share: Fraction) -> Fraction:
    """Return how probable ``count`` or fewer successes are when each trial has the given share."""
    return _weight(0, trials, share, count)


def _weight(first: int, trials: int, share: Fraction, last: int) -> Fraction:
    """Add the probabilities of the counts from ``first`` to ``last``; the share is inside of 0 and 1."""
    hit, whole = share.numerator, share.denominator
    miss = whole - hit
    term, total = miss**trials, 0  # the weight of no success, over whole**trials
    for count in range(last + 1):
        if count >= first:
            total += term
        term = term * (trials - count) * hit // ((count + 1) * miss)
    return Fraction(total, whole**trials)
