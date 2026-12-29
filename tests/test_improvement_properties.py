# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — properties of the improvement score
"""Hold the score to properties over generated cohorts.

The cohorts are small and often degenerate: epochs without blocks, equal values, few epochs, blocks
without samples. The oracle of the numbers is the standard library's own statistics on the epochs.
"""

from __future__ import annotations

import math
import statistics
from decimal import Decimal
from pathlib import Path
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from improvement_documents import ALTERNATIVES, ARMS, changed, cohort, eligible, encode, excluded
from probantia_experiments.improvement import differences, score

# Hypothesis keeps its character tables in a directory: the ignored tool cache, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
#: No example database: a failure prints the example, and nothing depends on an earlier run.
PROFILE = settings(database=None, deadline=None, max_examples=60)
VALUES = st.sampled_from([0, 2, -2]) | st.integers(-9000, 9000)


@st.composite
def _blocks(draw: st.DrawFn) -> list[Any]:
    """Draw the blocks of one epoch: excluded, or with a value for every alternative and arm."""
    made: list[Any] = []
    for at in range(draw(st.integers(0, 3))):
        if draw(st.integers(0, 4)) == 0:
            made.append(excluded(f"block-{at}"))
            continue
        samples = draw(st.none() | st.tuples(*[st.integers(1, 500)] * len(ARMS)))
        block = eligible(f"block-{at}", "0", "0", samples=samples)
        for alternative in ALTERNATIVES:
            for arm in ARMS:
                block["improvements"][alternative][arm] = str(Decimal(draw(VALUES)).scaleb(-5))
        made.append(block)
    return made


COHORTS = st.builds(
    cohort,
    st.lists(_blocks(), max_size=8),
    complete=st.sampled_from([True, True, True, False]),
    minimum_epochs=st.integers(2, 5),
    minimum_eligible_blocks=st.integers(1, 2),
    interval_level=st.sampled_from(["0.95", "0.5", "0.80"]),
)


def _epoch_means(document: Any, alternative: str) -> list[float]:
    """Return the mean of every eligible epoch, computed without the package."""
    found = []
    for epoch in document["epochs"]:
        blocks = [block for block in epoch["blocks"] if block["excluded_for"] is None]
        if len(blocks) >= document["rule"]["minimum_eligible_blocks"]:
            arms = [
                float(value)
                for one in blocks
                for value in one["improvements"][alternative].values()
            ]
            found.append(math.fsum(arms) / len(arms))
    return found


@PROFILE
@given(COHORTS)
def test_a_score_agrees_with_plain_statistics(document: Any) -> None:
    """Agree on the mean and the spread, order the bounds and confirm the printed score."""
    data = encode(document)
    found: Any = score(data)
    primary = found["primary"]
    assert primary["inference"]["k"] == len(_epoch_means(document, "trend"))
    for name, component in (primary["components"] or {}).items():
        values = _epoch_means(document, name)
        assert math.isclose(float(component["mean"]), statistics.fmean(values), abs_tol=1e-15)
        assert math.isclose(float(component["sd"]), statistics.stdev(values), abs_tol=1e-15)
        assert float(component["lower_bound"]) <= float(component["mean"])
        assert float(component["width"]) >= 0
        pooled = found["secondary"]["epoch_bootstrap"]["estimates"][name]
        assert min(values) - 1e-15 <= float(pooled["lower"]) <= float(pooled["upper"])
        assert float(pooled["upper"]) <= max(values) + 1e-15
    environment = {"implementation": "CPython", "machine": "", "python": "3"}
    record = {
        "schema_id": "probantia_experiments.improvement_score.v1",
        "status": "scored",
        **found,
        "numeric_environment": environment,
    }
    assert differences(encode(record), data) == ()


@PROFILE
@given(COHORTS, st.randoms(use_true_random=False))
def test_the_order_of_epochs_and_blocks_decides_nothing(document: Any, chance: Any) -> None:
    """Give the same components, conditions, counts and outcome for every order."""
    turned = changed(document, {})
    chance.shuffle(turned["epochs"])
    for epoch in turned["epochs"]:
        chance.shuffle(epoch["blocks"])
    one: Any = score(encode(document))["primary"]
    other: Any = score(encode(turned))["primary"]
    for name in ("components", "conditions", "counts", "inference", "outcome"):
        assert one[name] == other[name]


@PROFILE
@given(COHORTS, st.integers(1, 9000))
def test_a_better_model_never_loses_a_bound(document: Any, added: int) -> None:
    """Move every bound up when every value grows by the same amount, and keep every width."""
    better = changed(document, {})
    for epoch in better["epochs"]:
        for block in epoch["blocks"]:
            for by_arm in (block["improvements"] or {}).values():
                for arm, value in by_arm.items():
                    by_arm[arm] = str(Decimal(value) + Decimal(added).scaleb(-5))
    before: Any = score(encode(document))["primary"]
    after: Any = score(encode(better))["primary"]
    for name, component in (before["components"] or {}).items():
        moved = after["components"][name]
        assert moved["width"] == component["width"] and moved["sd"] == component["sd"]
        shift = float(moved["lower_bound"]) - float(component["lower_bound"])
        assert math.isclose(shift, added / 10**5, abs_tol=1e-15)
