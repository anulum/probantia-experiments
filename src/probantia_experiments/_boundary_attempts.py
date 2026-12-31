# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — results of a boundary study
"""Read the results of a boundary study and refuse what does not hold together.

The results are a folder: ``attempts.json`` says for every planned point what became of its
reference and of its rollout, and ``reference/`` and ``rollout/`` hold one file for each of them.
Each file has the digest that the document states, and each says the same as its state.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import Final, Literal

from probantia_admission.adapter import Bundle

from probantia_experiments._boundary_plan import MAX_POINTS, BoundaryPlan
from probantia_experiments._cohort_form import IDENTIFIER
from probantia_experiments._document_files import parse_document, read_document_file
from probantia_experiments._document_form import DIGEST, Members, matching
from probantia_experiments._strict_json import JsonValue
from probantia_experiments._trajectory import Trajectory, first_fault, read_trajectory
from probantia_experiments.refusal import DocumentError

ATTEMPTS_FILE = "attempts.json"
ATTEMPTS_SCHEMA = "probantia_experiments.boundary_attempts.v1"

type AttemptState = Literal["complete", "failed", "incomplete", "not_acquired"]

#: Every ground on which a study refuses results, in the order in which they are looked for.
REFUSAL_GROUNDS = (
    "attempts_missing",
    "attempts_refused",
    "other_points",
    "other_files",
    "other_bytes",
    "broken_file",
    "broken_reference",
    "misstated_rollout",
)

_SCHEMA = re.compile(re.escape(ATTEMPTS_SCHEMA))
_STATES: Final[dict[str, AttemptState]] = {
    "complete": "complete",
    "failed": "failed",
    "incomplete": "incomplete",
    "not_acquired": "not_acquired",
}
_STATE = re.compile("|".join(_STATES))


@dataclass(frozen=True, slots=True)
class Attempt:
    """What became of one reference or rollout; ``trajectory`` is None when nobody acquired it.

    An attempt has ``failed`` when its last packet breaks a rule. One that ends early without such
    a packet is ``incomplete``: nobody has seen the model fail. ``sha256`` is the digest of its file.
    """

    state: AttemptState
    sha256: str | None
    trajectory: Trajectory | None


@dataclass(frozen=True, slots=True)
class Results:
    """The results of a study: the model, its report, and both attempts for every planned point."""

    model_sha256: str
    report_sha256: str
    references: Mapping[str, Attempt]
    rollouts: Mapping[str, Attempt]


class ResultsRefusedError(Exception):
    """The results do not hold, on one of the grounds."""

    def __init__(self, ground: str) -> None:
        super().__init__(ground)
        self.ground = ground


@dataclass(frozen=True, slots=True)
class _Stated:
    state: AttemptState
    sha256: str | None


def _attempt(value: JsonValue, where: str) -> _Stated:
    entry = Members(value, where)
    state = _STATES[matching(*entry.take("state"), _STATE)]
    digest = entry.maybe("sha256", lambda found, at: matching(found, at, DIGEST))
    entry.close()
    if (digest is None) != (state == "not_acquired"):
        raise DocumentError("invalid_value", f"{where}.sha256 does not go with the state")
    return _Stated(state, digest)


def _point(value: JsonValue, where: str) -> tuple[str, _Stated, _Stated]:
    entry = Members(value, where)
    name = entry.matching("name", IDENTIFIER)
    reference, rollout = _attempt(*entry.take("reference")), _attempt(*entry.take("rollout"))
    entry.close()
    if reference.state not in ("complete", "not_acquired"):
        raise DocumentError("invalid_value", f"{where}.reference is complete or not acquired")
    return name, reference, rollout


def _read_document(value: JsonValue) -> tuple[str, str, list[tuple[str, _Stated, _Stated]]]:
    entry = Members(value, "the attempts")
    entry.matching("schema_id", _SCHEMA)
    model, report = entry.digest("model_sha256"), entry.digest("report_sha256")
    points = [_point(*item) for item in entry.array("points", MAX_POINTS)]
    entry.close()
    return model, report, points


def _trajectory(bundle: Bundle, file: str, stated: _Stated, plan: BoundaryPlan) -> Attempt:
    """Read one file and hold it to its digest and to its form."""
    if stated.sha256 is None:
        return Attempt(stated.state, None, None)
    data = read_document_file(bundle.folder / file)
    if sha256(data).hexdigest() != stated.sha256:
        raise ResultsRefusedError("other_bytes")
    found = read_trajectory(data, plan)
    if found is None:
        raise ResultsRefusedError("broken_file")
    return Attempt(stated.state, stated.sha256, found)


def _is_misstated(attempt: Attempt, plan: BoundaryPlan) -> bool:
    """Say whether a file says something else than its state.

    Nothing comes after a packet that breaks a rule, because nobody may invent a recovery.
    """
    if attempt.trajectory is None:
        return False
    steps, fault = len(attempt.trajectory.states), first_fault(attempt.trajectory, plan)
    if attempt.state == "failed":
        return fault is None or fault != steps - 1
    return fault is not None or (steps == plan.steps) != (attempt.state == "complete")


def read_results(bundle: Bundle, plan: BoundaryPlan) -> Results:
    """Read the results in a folder and refuse them on the first ground that applies.

    Parameters
    ----------
    bundle : Bundle
        The folder with the list of its files.
    plan : BoundaryPlan
        The plan of the study.

    Returns
    -------
    Results
        Every planned point with what became of it.

    Raises
    ------
    ResultsRefusedError
        With one of the declared grounds.
    """
    if ATTEMPTS_FILE not in bundle.files:
        raise ResultsRefusedError("attempts_missing")
    try:
        document = parse_document(read_document_file(bundle.folder / ATTEMPTS_FILE))
        model, report, points = _read_document(document)
    except DocumentError:
        raise ResultsRefusedError("attempts_refused") from None
    if [name for name, _, _ in points] != [point.name for point in plan.points]:
        raise ResultsRefusedError("other_points")
    stated = {
        f"{kind}/{name}": attempt
        for name, reference, rollout in points
        for kind, attempt in (("reference", reference), ("rollout", rollout))
    }
    present = {file for file, attempt in stated.items() if attempt.sha256 is not None}
    if {ATTEMPTS_FILE, *present} != set(bundle.files):
        raise ResultsRefusedError("other_files")
    read = {file: _trajectory(bundle, file, one, plan) for file, one in stated.items()}
    references = {name: read[f"reference/{name}"] for name, _, _ in points}
    rollouts = {name: read[f"rollout/{name}"] for name, _, _ in points}
    if any(_is_misstated(one, plan) for one in references.values()):
        raise ResultsRefusedError("broken_reference")
    if any(_is_misstated(one, plan) for one in rollouts.values()):
        raise ResultsRefusedError("misstated_rollout")
    return Results(model, report, references, rollouts)
