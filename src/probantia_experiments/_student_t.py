# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — quantiles of Student's t distribution
"""Compute quantiles of Student's t distribution for whole degrees of freedom.

With the angle ``theta = arctan(t / sqrt(v))``, the probability that a variable with ``v`` degrees
of freedom lies between ``-t`` and ``t`` is a finite sum of powers of ``cos(theta)`` (Abramowitz
and Stegun, *Handbook of Mathematical Functions*, 26.7.3 for odd and 26.7.4 for even ``v``). The sum
has no truncation error. The arctangent and pi come from the Taylor series of the arctangent after
ten halvings of the angle; the first term left out is below ``1e-90``. All arithmetic is decimal
with eighty digits, so the results are the same on every platform.

The quantile is the root of that probability minus its target, found by Newton's method from zero.
The probability is concave for positive ``t``: every step stays on the left of the root, up to the
rounding of the arithmetic, and none is too long. For at most 1000 epochs and a tail of at
least ``5e-13`` each side, fewer than ``STEPS`` steps reach the root with an error below ``1e-30``.
The tests enclose the root on both sides at the edges of that range, and compare the quantiles with
a published table, with closed forms and with an integration of the density.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Context, Decimal, localcontext
from fractions import Fraction

CONTEXT = Context(prec=80, rounding=ROUND_HALF_EVEN)
STEPS = 64
_HALVINGS = 10
_TERMS = 17


def to_decimal(value: Fraction) -> Decimal:
    """Return the decimal number next to an exact one, in the precision of the current context."""
    return Decimal(value.numerator) / Decimal(value.denominator)


def _arctangent(value: Decimal) -> Decimal:
    for _ in range(_HALVINGS):
        value /= 1 + (1 + value * value).sqrt()
    power, total = value, Decimal(0)
    for divisor in range(1, 2 * _TERMS, 2):
        total += power / divisor
        power *= -value * value
    return Decimal(2) ** _HALVINGS * total


def central_probability(t: Decimal, freedom: int) -> tuple[Decimal, Decimal]:
    """Return the probability of the interval from ``-t`` to ``t`` and its derivative.

    Both are in the precision of the current context.

    Parameters
    ----------
    t : Decimal
        The upper end of the interval, not negative.
    freedom : int
        The degrees of freedom, at least one.

    Returns
    -------
    Decimal
        The probability.
    Decimal
        Its derivative by ``t``.
    """
    odd = freedom % 2
    hypotenuse = (freedom + t * t).sqrt()
    sine, square = t / hypotenuse, freedom / hypotenuse**2
    term = square.sqrt() ** odd
    total = Decimal(0)
    for n in range(2 + odd, freedom + 1, 2):
        total += term
        term *= square * (n - 1) / n
    angle = _arctangent(t / Decimal(freedom).sqrt()) * odd
    scale = (2 / (4 * _arctangent(Decimal(1)))) ** odd
    return scale * (angle + sine * total), scale * term * freedom / hypotenuse


def upper_quantile(tail: Fraction, freedom: int) -> Decimal:
    """Return the ``t`` that a variable exceeds with the given probability.

    Parameters
    ----------
    tail : Fraction
        The probability above ``t``, below one half.
    freedom : int
        The degrees of freedom, at least one.

    Returns
    -------
    Decimal
        The quantile at ``1 - tail``.
    """
    with localcontext(CONTEXT):
        target = 1 - 2 * to_decimal(tail)
        t = Decimal(0)
        for _ in range(STEPS):
            probability, slope = central_probability(t, freedom)
            t += (target - probability) / slope
        return t
