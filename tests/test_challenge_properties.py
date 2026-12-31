# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — random tests of planted challenges
"""Score random answers to random challenges, and count them here without the package.

A challenge has one or two classes of defects and up to twelve recipes of each kind, and every recipe
makes one to three files. What a class shows is computed again from the counts.
"""

from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from math import comb
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from challenge_documents import draft, encoded, sealed
from probantia_experiments.challenge import score

# Hypothesis keeps its character tables in a directory: the ignored tool cache, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
SAID = st.sampled_from(["accepted", "refused", "unanswered"])


@st.composite
def _drafts(draw: st.DrawFn) -> Any:
    """Draw a draft in which a check without a mistake can hold."""
    classes = draw(st.sampled_from([["one"], ["one", "two"]]))
    files = [
        {"file": f"{kind}-{at}-{copy}", "recipe": f"{kind}-{at}", "defect": kind}
        for kind in (None, *classes)
        for at in range(draw(st.integers(5, 12)))
        for copy in range(draw(st.integers(1, 3)))
    ]
    rule = {
        "alpha": draw(st.sampled_from(["0.05", "0.2", "0.4999"])),
        "maximum_false_alarms": draw(st.sampled_from(["0.5", "0.75"])),
        "minimum_noticed": {name: draw(st.sampled_from(["0.5", "0.25"])) for name in classes},
    }
    return {**draft(), "rule": rule, "files": files}


def _finding(right: int, recipes: int, share: Fraction, alpha: Fraction, questions: int) -> str:
    """Decide by counting: every outcome of the recipes with its probability."""
    weight = [
        comb(recipes, at) * share**at * (1 - share) ** (recipes - at) for at in range(recipes + 1)
    ]
    if sum(weight[right:]) <= alpha:
        return "held"
    return "failed" if sum(weight[: right + 1]) * questions <= alpha else "undecided"


@settings(database=None, deadline=None, max_examples=25)
@given(stated=_drafts(), data=st.data())
def test_a_score_counts_as_the_documentation_says(stated: Any, data: st.DataObject) -> None:
    """Compare counts, findings and the outcome with those that are computed here."""
    with TemporaryDirectory() as folder:
        challenge = sealed(Path(folder), stated)
        said = data.draw(
            st.fixed_dictionaries({case: SAID for case in sorted(challenge.recipes)}), label="said"
        )
        answers = challenge.answers()
        answers["answers"] = [{"sha256": case, "answer": word} for case, word in said.items()]
        path = Path(folder) / "answers.json"
        path.write_bytes(encoded(answers))
        found: Any = score(challenge.planted, challenge.key, path)
    right: dict[str | None, dict[str, bool]] = defaultdict(dict)
    for case, word in said.items():
        defect, recipe = challenge.defects[case], challenge.recipes[case]
        fits = word == ("accepted" if defect is None else "refused")
        right[defect][recipe] = right[defect].get(recipe, True) and fits
    rule = stated["rule"]
    shares = {
        None: 1 - Fraction(rule["maximum_false_alarms"]),
        **{name: Fraction(share) for name, share in rule["minimum_noticed"].items()},
    }
    expected = {
        kind: {
            "recipes": len(recipes),
            "right": sum(recipes.values()),
            "wrong": sorted(name for name, fits in recipes.items() if not fits),
            "finding": _finding(
                sum(recipes.values()),
                len(recipes),
                shares[kind],
                Fraction(rule["alpha"]),
                len(right),
            ),
        }
        for kind, recipes in right.items()
    }
    findings = {entry["finding"] for entry in expected.values()}
    assert found["without_defect"] == expected.pop(None)
    assert found["classes"] == expected
    assert found["outcome"] == next(
        word for word in ("failed", "undecided", "held") if word in findings
    )
    assert found["unanswered"] == [*said.values()].count("unanswered")
