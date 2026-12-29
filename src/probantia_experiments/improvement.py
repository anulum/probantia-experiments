# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — score of a paired improvement over three alternatives
"""Decide by a frozen rule whether one model improves on three alternatives, epoch by epoch.

A cohort document states paired improvements: for every block and arm, by how much the model was
better than each of three alternatives, as a mean that was already taken over the arm's samples.
The blocks lie in epochs, such as the days of a study. Blocks of one epoch share its conditions, so
the epoch is the unit of inference: ``K`` epochs give ``K - 1`` degrees of freedom, however many
blocks they hold.

For every alternative the score has a one-sided lower confidence bound of the mean improvement from
Student's t distribution, and the width of a two-sided interval. The model improves on the
alternatives only if it improves on each of them, so every one of the three bounds has to pass, and
no correction for testing three is needed (an intersection-union test; Berger, Technometrics 24,
1982, pages 295 to 300). One of six outcomes follows in a fixed order. The score
states every condition beside it, all denominators and everything that was left out.

The command scores a document, and checks a score that somebody else hands over by computing it
again:

.. code-block:: text

    probantia-experiments improvement score COHORT
    probantia-experiments improvement verify SCORE COHORT

The numbers do not depend on the platform, so the comparison is exact.
"""

from __future__ import annotations

import platform
import re
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TextIO

from probantia_experiments._cohort_form import read_cohort
from probantia_experiments._command_report import (
    FileFault,
    emit,
    fault,
    invalid_invocation,
    named_file,
    report,
)
from probantia_experiments._document_files import parse_document, read_document_file
from probantia_experiments._primary_result import primary_result
from probantia_experiments._secondary_estimates import secondary_estimates
from probantia_experiments._strict_json import JsonValue, canonical_bytes, canonical_sha256

__all__ = ["Difference", "differences", "main", "score"]

SCORE_SCHEMA = "probantia_experiments.improvement_score.v1"
_ENVIRONMENT_TEXT = re.compile(r"[ -~]{0,64}")
_USAGE = (
    "usage: probantia-experiments improvement score COHORT\n"
    "       probantia-experiments improvement verify SCORE COHORT\n"
    "score prints the score of a cohort document; verify computes it again and compares.\n"
    "Exit 0 scored or confirmed, whatever the outcome is, 5 the score differs, 2 refused,\n"
    "3 unavailable file, 4 invalid invocation.\n"
)

type DifferenceCode = Literal[
    "alternative_set_incomplete",
    "another_cohort",
    "component_inconsistent",
    "conditions_inconsistent",
    "counts_inconsistent",
    "exclusions_inconsistent",
    "inference_unit_not_epoch",
    "invalid_environment",
    "invalid_value",
    "missing_field",
    "outcome_inconsistent",
    "precedence_not_exact",
    "primary_digest_mismatch",
    "projection_digest_mismatch",
    "relation_inconsistent",
    "rule_inconsistent",
    "secondary_inconsistent",
    "secondary_not_bound_to_primary",
    "unexpected_field",
]

#: What a difference at a place means. The first form that the whole place has decides.
_MEANINGS: tuple[tuple[str, DifferenceCode], ...] = (
    (r"primary\.components", "alternative_set_incomplete"),
    (r"primary\.components\.\w+\.relations.*", "relation_inconsistent"),
    (r"primary\.components.*", "component_inconsistent"),
    (r"primary\.(registration|planning|cohort)_sha256", "another_cohort"),
    (r"primary\.projection_sha256", "projection_digest_mismatch"),
    (r"primary\.inference.*", "inference_unit_not_epoch"),
    (r"primary\.precedence", "precedence_not_exact"),
    (r"primary\.counts.*", "counts_inconsistent"),
    (r"primary\.excluded.*", "exclusions_inconsistent"),
    (r"primary\.conditions.*", "conditions_inconsistent"),
    (r"primary\.outcome", "outcome_inconsistent"),
    (r"primary\.rule.*", "rule_inconsistent"),
    (r"primary_sha256", "primary_digest_mismatch"),
    (r"secondary\.\w+\.(primary|projection)_sha256", "secondary_not_bound_to_primary"),
    (r"secondary.*", "secondary_inconsistent"),
    (r"numeric_environment.*", "invalid_environment"),
    (r".*", "invalid_value"),
)


@dataclass(frozen=True, slots=True)
class Difference:
    """One place at which a score is not the score of its cohort.

    Attributes
    ----------
    code : DifferenceCode
        What the difference means, one of a closed list.
    place : str
        Where it is, by the names of the members; empty for the whole document.
    """

    code: DifferenceCode
    place: str


def score(cohort: bytes) -> dict[str, JsonValue]:
    """Score a cohort document. The same document gives the same score on every platform.

    :class:`~probantia_experiments.refusal.DocumentError` refuses a document that is not strict
    JSON or departs from its closed form.

    Parameters
    ----------
    cohort : bytes
        The document of the cohort, strict JSON.

    Returns
    -------
    dict[str, JsonValue]
        ``primary``, the primary result with the outcome; ``primary_sha256``, the digest of its
        canonical form; and ``secondary``, three other estimates that name the primary result by
        its digests and cannot change it.

    Examples
    --------
    >>> import json
    >>> def epoch(number, value):
    ...     by_arm = {"short": value, "long": value}
    ...     block = {
    ...         "block_id": "block-1",
    ...         "excluded_for": None,
    ...         "improvements": {"constant": by_arm, "trend": by_arm, "last_value": by_arm},
    ...         "samples": None,
    ...     }
    ...     return {"epoch_id": f"epoch-{number}", "blocks": [block]}
    >>> cohort = {
    ...     "schema_id": "probantia_experiments.improvement_cohort.v1",
    ...     "registration_sha256": "1" * 64,
    ...     "planning_sha256": "2" * 64,
    ...     "enrolment_complete": True,
    ...     "rule": {
    ...         "unit": "bits_per_question",
    ...         "margin": "0.03",
    ...         "alpha": "0.05",
    ...         "interval_level": "0.95",
    ...         "maximum_width": "0.2",
    ...         "minimum_epochs": 3,
    ...         "minimum_eligible_blocks": 1,
    ...         "alternatives": ["constant", "trend", "last_value"],
    ...         "arms": ["short", "long"],
    ...     },
    ...     "epochs": [epoch(1, "0.10"), epoch(2, "0.12"), epoch(3, "0.14")],
    ... }
    >>> primary = score(json.dumps(cohort).encode())["primary"]
    >>> primary["outcome"]
    'practically_established'
    >>> primary["components"]["trend"]["display"]["lower_bound"]
    '0.0862829107831'
    >>> cohort["enrolment_complete"] = False
    >>> score(json.dumps(cohort).encode())["primary"]["outcome"]
    'incomplete_enrolment'
    """
    read = read_cohort(parse_document(cohort))
    primary = primary_result(read)
    bound: dict[str, JsonValue] = {
        "primary_sha256": canonical_sha256(primary),
        "projection_sha256": primary["projection_sha256"],
    }
    secondary: dict[str, JsonValue] = {
        method: {**estimate, **bound} for method, estimate in secondary_estimates(read).items()
    }
    return {
        "primary": primary,
        "primary_sha256": bound["primary_sha256"],
        "secondary": secondary,
    }


def _own_environment() -> dict[str, JsonValue]:
    return {
        "implementation": platform.python_implementation(),
        "machine": platform.machine(),
        "python": platform.python_version(),
    }


def _record(
    scored: dict[str, JsonValue], environment: dict[str, JsonValue]
) -> dict[str, JsonValue]:
    """Return the score as the command prints it, with the environment that computed it."""
    return {
        "schema_id": SCORE_SCHEMA,
        "status": "scored",
        **scored,
        "numeric_environment": environment,
    }


def _meaning(place: str) -> DifferenceCode:
    return next(code for form, code in _MEANINGS if re.fullmatch(form, place))


def _compared(stored: JsonValue, computed: JsonValue, place: str = "") -> Iterator[Difference]:
    """Return every place at which two values differ, and never what stands there."""
    if not isinstance(stored, dict) or not isinstance(computed, dict):
        if canonical_bytes(stored) != canonical_bytes(computed):
            yield Difference(_meaning(place), place)
        return
    for name, value in computed.items():
        inner = f"{place}.{name}".lstrip(".")
        if name in stored:
            yield from _compared(stored[name], value, inner)
        else:
            lost = place == "primary.components"
            yield Difference("alternative_set_incomplete" if lost else "missing_field", inner)
    if stored.keys() - computed.keys():
        yield Difference("unexpected_field", place)


def _found(stored: JsonValue, scored: dict[str, JsonValue]) -> tuple[Difference, ...]:
    """Compare a record with a score and accept any environment that has the right form."""
    environment = _own_environment()
    given = stored.get("numeric_environment") if isinstance(stored, dict) else None
    if isinstance(given, dict):
        environment |= {
            name: text
            for name, text in given.items()
            if name in environment and isinstance(text, str) and _ENVIRONMENT_TEXT.fullmatch(text)
        }
    return tuple(_compared(stored, _record(scored, environment)))


def differences(record: bytes, cohort: bytes) -> tuple[Difference, ...]:
    """Compare a recorded score with the score of its cohort, computed again.

    :class:`~probantia_experiments.refusal.DocumentError` refuses a record or a cohort that is not
    strict JSON, and a cohort that departs from its closed form.

    Parameters
    ----------
    record : bytes
        The score as the command printed it, strict JSON.
    cohort : bytes
        The document of the cohort that it should be the score of.

    Returns
    -------
    tuple[Difference, ...]
        Every place at which the two differ, in the order of the record; empty when the recorded
        score is the score of the cohort. The environment in which the score was computed may be
        any.
    """
    return _found(parse_document(record), score(cohort))


def _score(output: TextIO, cohort: Path) -> int:
    with named_file("COHORT"):
        scored = score(read_document_file(cohort))
    return report(output, _record(scored, _own_environment()), 0)


def _verify(output: TextIO, record: Path, cohort: Path) -> int:
    with named_file("COHORT"):
        scored = score(read_document_file(cohort))
    with named_file("SCORE"):
        stored = parse_document(read_document_file(record))
    found = _found(stored, scored)
    content: dict[str, JsonValue] = {
        "status": "differs" if found else "confirmed",
        "primary_sha256": scored["primary_sha256"],
        "differences": [{"code": one.code, "place": one.place} for one in found],
    }
    return report(output, content, 5 if found else 0)


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the improvement command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``score COHORT`` or ``verify SCORE COHORT``; the process arguments when omitted.
        ``--help``, alone or after one of the two words, prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for a scored cohort, whatever its outcome is, and for a confirmed score; 5 for a
        score that differs from the one computed again. 2 when a document is refused, 3 for a file
        that cannot be read and 4 for an invalid invocation. A report that cannot be written turns
        a lower code into 3. Help exits zero.

    Examples
    --------
    >>> main(["verify", "score.json"])
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    4
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"]) or arguments[1:] in (["--help"], ["-h"]):
        return emit(stream, _USAGE, 0)
    try:
        if len(arguments) == 2 and arguments[0] == "score":
            return _score(stream, Path(arguments[1]))
        if len(arguments) == 3 and arguments[0] == "verify":
            return _verify(stream, Path(arguments[1]), Path(arguments[2]))
    except FileFault as stopped:
        return fault(stream, stopped)
    return invalid_invocation(stream)
