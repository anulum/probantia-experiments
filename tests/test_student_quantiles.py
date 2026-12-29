# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — quantiles of Student's t against published values and other methods
"""Hold the quantiles of Student's t to a published table, closed forms and an integration.

The table is the one of the NIST/SEMATECH e-Handbook of Statistical Methods, section 1.3.6.7.2.
The integration sums the density with Simpson's rule and takes its constant from the logarithm of
the gamma function, so it shares no formula with the finite sums of the package.
"""

from __future__ import annotations

import math
from decimal import Decimal, localcontext
from fractions import Fraction

import pytest

from probantia_experiments._student_t import (
    CONTEXT,
    central_probability,
    to_decimal,
    upper_quantile,
)

TAILS = [Fraction(1, 10), Fraction(1, 20), Fraction(1, 40), Fraction(1, 100), Fraction(1, 200)]
TABLE = {
    1: ["3.078", "6.314", "12.706", "31.821", "63.657"],
    2: ["1.886", "2.920", "4.303", "6.965", "9.925"],
    3: ["1.638", "2.353", "3.182", "4.541", "5.841"],
    4: ["1.533", "2.132", "2.776", "3.747", "4.604"],
    5: ["1.476", "2.015", "2.571", "3.365", "4.032"],
    10: ["1.372", "1.812", "2.228", "2.764", "3.169"],
    11: ["1.363", "1.796", "2.201", "2.718", "3.106"],
    19: ["1.328", "1.729", "2.093", "2.539", "2.861"],
    30: ["1.310", "1.697", "2.042", "2.457", "2.750"],
    99: ["1.290", "1.660", "1.984", "2.365", "2.626"],
    100: ["1.290", "1.660", "1.984", "2.364", "2.626"],
}
#: The smallest tail that a document can ask for: half of what an interval level leaves.
SMALLEST_TAIL = Fraction(5, 10**13)
ERROR = Decimal("1e-30")


def _integral(t: float, freedom: int) -> float:
    """Return the probability between zero and ``t`` by Simpson's rule on the density."""
    constant = math.exp(math.lgamma((freedom + 1) / 2) - math.lgamma(freedom / 2))
    constant /= math.sqrt(freedom * math.pi)
    steps = 4000
    width = t / steps
    ordinates = [
        constant * math.pow(1 + (at * width) ** 2 / freedom, -(freedom + 1) / 2)
        for at in range(steps + 1)
    ]
    inner = 4 * math.fsum(ordinates[1:-1:2]) + 2 * math.fsum(ordinates[2:-1:2])
    return (ordinates[0] + inner + ordinates[-1]) * width / 3


@pytest.mark.parametrize("freedom", TABLE)
def test_the_quantiles_are_the_published_ones(freedom: int) -> None:
    """Round to every value of the published table."""
    found = [f"{upper_quantile(tail, freedom):.3f}" for tail in TAILS]
    assert found == TABLE[freedom]


@pytest.mark.parametrize("tail", [*TAILS, Fraction(499_999, 1_000_000), Fraction(1, 10**12)])
def test_the_quantiles_have_their_closed_forms(tail: Fraction) -> None:
    """Agree with the formulas for one, two and four degrees of freedom to 25 digits."""
    with localcontext(CONTEXT):
        share = 4 * to_decimal(tail * (1 - tail))
        two = (1 - 2 * to_decimal(tail)) * (2 / share).sqrt()
        assert abs(upper_quantile(tail, 2) / two - 1) < Decimal("1e-25")
        # With four degrees the central probability is s(3 - s^2)/2 for s = t/sqrt(4 + t^2).
        t = upper_quantile(tail, 4)
        sine = t / (4 + t * t).sqrt()
        assert abs(sine * (3 - sine * sine) / 2 - (1 - 2 * to_decimal(tail))) < Decimal("1e-25")
    cotangent = 1 / math.tan(math.pi * float(tail))
    assert math.isclose(upper_quantile(tail, 1), cotangent, rel_tol=1e-9)


@pytest.mark.parametrize("freedom", [1, 2, 3, 6, 7, 10, 19, 74, 75, 500, 999])
@pytest.mark.parametrize("tail", TAILS[1:3])
def test_an_integration_of_the_density_agrees(freedom: int, tail: Fraction) -> None:
    """Find the asked probability below the quantile without using a sum of the package."""
    quantile = float(upper_quantile(tail, freedom))
    assert math.isclose(_integral(quantile, freedom), 0.5 - float(tail), abs_tol=2e-11)


@pytest.mark.parametrize("freedom", [1, 2, 3, 4, 9, 10, 19, 100, 499, 998, 999])
@pytest.mark.parametrize(
    "tail", [SMALLEST_TAIL, Fraction(1, 10**12), Fraction(1, 20), Fraction(5 * 10**11 - 1, 10**12)]
)
def test_the_stated_error_holds_at_the_edges(freedom: int, tail: Fraction) -> None:
    """Enclose the root on both sides at the smallest and the largest tail and freedom."""
    quantile = upper_quantile(tail, freedom)
    with localcontext(CONTEXT):
        target = 1 - 2 * to_decimal(tail)
        below, _ = central_probability(quantile - ERROR, freedom)
        above, _ = central_probability(quantile + ERROR, freedom)
    assert below < target < above


def test_one_degree_of_freedom_has_the_angles_of_a_circle() -> None:
    """Agree with the angles whose tangents are roots, to more than the seventieth digit."""
    with localcontext(CONTEXT):
        root = Decimal(3).sqrt()
        for tangent, share in (
            (root, Decimal(2) / 3),
            (1 / root, Decimal(1) / 3),
            (Decimal(2).sqrt() - 1, Decimal(1) / 4),
        ):
            assert abs(central_probability(tangent, 1)[0] - share) < Decimal("1e-70")


@pytest.mark.parametrize("freedom", [1, 2, 3, 8, 21])
def test_the_derivative_is_the_slope_of_the_probability(freedom: int) -> None:
    """Agree with the difference quotient, and start from nothing at zero."""
    step = Decimal("1e-20")
    with localcontext(CONTEXT):
        for t in (Decimal("0.25"), Decimal(3)):
            _, slope = central_probability(t, freedom)
            quotient = (
                central_probability(t + step, freedom)[0]
                - central_probability(t - step, freedom)[0]
            ) / (2 * step)
            assert abs(slope - quotient) < Decimal("1e-35")
        assert central_probability(Decimal(0), freedom)[0] == 0
