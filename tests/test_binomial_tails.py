# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — tests of the binomial tails
"""Hold the tails against probabilities that are added up trial by trial."""

from __future__ import annotations

from fractions import Fraction
from itertools import pairwise
from pathlib import Path

from hypothesis import example, given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from probantia_experiments._binomial_tails import at_least, at_most
from probantia_experiments.challenge import decide, recipes_needed

# Hypothesis keeps its character tables in a directory: the ignored tool cache, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
SHARES = st.integers(1, 9999).map(lambda parts: Fraction(parts, 10_000))
ALPHAS = st.integers(1, 4999).map(lambda parts: Fraction(parts, 10_000))


def masses(trials: int, share: Fraction) -> list[Fraction]:
    """Return the probability of every count, one trial after the other."""
    found = [Fraction(1)]
    for _ in range(trials):
        found = [
            missed * (1 - share) + hit * share
            for hit, missed in pairwise([Fraction(0), *found, Fraction(0)])
        ]
    return found


@settings(database=None, deadline=None, max_examples=150)
@given(trials=st.integers(0, 24), share=SHARES)
def test_each_tail_is_the_sum_of_its_probabilities(trials: int, share: Fraction) -> None:
    """Compare both tails at every count, and find them whole at the ends."""
    expected = masses(trials, share)
    assert sum(expected) == 1
    for count in range(trials + 1):
        assert at_least(count, trials, share) == sum(expected[count:])
        assert at_most(count, trials, share) == sum(expected[: count + 1])


@settings(database=None, deadline=None, max_examples=100)
@given(recipes=st.integers(1, 40), share=SHARES, alpha=ALPHAS, questions=st.integers(1, 65))
def test_one_more_right_recipe_never_lowers_a_finding(
    recipes: int, share: Fraction, alpha: Fraction, questions: int
) -> None:
    """Order the findings, and let only one of the two hypotheses be refused."""
    order = ["failed", "undecided", "held"]
    found = [
        order.index(decide(right, recipes, share, alpha, questions)) for right in range(recipes + 1)
    ]
    assert found == sorted(found)
    for right in range(recipes + 1):
        assert at_least(right, recipes, share) > alpha or at_most(right, recipes, share) > alpha


@settings(database=None, deadline=None, max_examples=100)
@given(share=SHARES, alpha=ALPHAS)
@example(share=Fraction(9, 10), alpha=Fraction(1, 20))
@example(share=Fraction(9999, 10_000), alpha=Fraction(1, 10_000))
def test_as_many_recipes_as_needed_can_hold_and_one_fewer_cannot(
    share: Fraction, alpha: Fraction
) -> None:
    """Let a check without a mistake hold at the number, and not below it."""
    needed = recipes_needed(share, alpha)
    assert 1 <= needed <= 10_001
    assert needed == 10_001 or share**needed <= alpha
    assert needed == 1 or share ** (needed - 1) > alpha


def test_a_tail_that_equals_the_level_decides() -> None:
    """Take the level itself as rare enough, for holding, for failing and for the number of recipes."""
    half, quarter = Fraction(1, 2), Fraction(1, 4)
    assert at_least(2, 2, half) == at_most(0, 2, half) == quarter
    assert [decide(right, 2, half, quarter, 1) for right in (0, 1, 2)] == [
        "failed",
        "undecided",
        "held",
    ]
    assert decide(0, 2, half, quarter, 2) == "undecided"
    assert recipes_needed(half, quarter) == 2


def test_the_numbers_of_recipes_that_the_pages_state() -> None:
    """Compute the examples of the documentation."""
    level = Fraction(1, 20)
    assert [recipes_needed(Fraction(tenths, 10), level) for tenths in (5, 8, 9)] == [5, 14, 29]
