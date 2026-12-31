# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — properties a fuzzer holds the package to
"""Hold the readers of documents to their promises for one arbitrary document.

The fuzzing engine calls the checks with bytes of its own making; the tests call them with the
documents worth keeping.
The engine starts from the files of the wheel check, which hold sound cohorts, a sound plan and
the sound documents of a planted challenge.
"""

from __future__ import annotations

import json
import zipfile
from collections.abc import Mapping
from pathlib import Path

from probantia_experiments._boundary_plan import BoundaryPlan, read_boundary_plan
from probantia_experiments._challenge_form import read_answers, read_draft, read_key, read_set
from probantia_experiments._document_files import parse_document
from probantia_experiments._strict_json import (
    JsonValue,
    StrictJsonError,
    canonical_bytes,
    parse_strict,
)
from probantia_experiments._study_plan import Plan, read_plan
from probantia_experiments.improvement import score
from probantia_experiments.refusal import DocumentError

#: The largest document the reader is given; the engine stays far below it.
MAX_DOCUMENT_BYTES = 1 << 16


def require_canonical_form(value: JsonValue, canonical: bytes) -> None:
    """Require bytes to be the canonical form of a value.

    Parameters
    ----------
    value : JsonValue
        A value of the strict space.
    canonical : bytes
        The bytes said to be its canonical form.

    Raises
    ------
    AssertionError
        When the bytes do not read back as themselves, or differ from the independent encoder.
    """
    if canonical_bytes(parse_strict(canonical, max_bytes=MAX_DOCUMENT_BYTES)) != canonical:
        raise AssertionError("the canonical form does not read back as itself")
    # For ASCII text the standard library's sorted, compact output is an independent encoder of this form.
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if text.isascii() and text.encode("ascii") != canonical:
        raise AssertionError("the canonical form differs from the independent encoder")


def check_strict_json(data: bytes) -> None:
    """Require a refusal by name, or a value with a stable and independently confirmed canonical form.

    Any other exception passes through, so the engine reports it as a finding.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        value = parse_strict(data, max_bytes=MAX_DOCUMENT_BYTES)
    except StrictJsonError:
        return
    require_canonical_form(value, canonical_bytes(value))


def require_same_score(scored: Mapping[str, JsonValue], again: Mapping[str, JsonValue]) -> None:
    """Require a cohort to have one score, whatever the layout of its document is.

    Parameters
    ----------
    scored : Mapping[str, JsonValue]
        The score of a document as it was received.
    again : Mapping[str, JsonValue]
        The score of its canonical form.

    Raises
    ------
    AssertionError
        When the two differ.
    """
    if scored != again:
        raise AssertionError("the canonical form of a cohort has another score")


def check_cohort(data: bytes) -> None:
    """Require a cohort to be refused by name, or to have the score of its canonical form.

    Any other exception passes through, so the engine reports it as a finding. That includes a
    refusal of the canonical form.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        scored = score(data)
    except DocumentError:
        return
    require_same_score(scored, score(canonical_bytes(parse_document(data))))


def require_same_plan(plan: Plan, again: Plan) -> None:
    """Require a plan to say one thing, whatever the layout of its document is.

    Parameters
    ----------
    plan : Plan
        The plan as its document was received.
    again : Plan
        The plan of its canonical form.

    Raises
    ------
    AssertionError
        When the two differ.
    """
    if plan != again:
        raise AssertionError("the canonical form of a plan says something else")


def check_plan(data: bytes) -> None:
    """Require the plan of a study to be refused by name, or to say the same in its canonical form.

    Any other exception passes through, so the engine reports it as a finding. That includes a
    refusal of the canonical form.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        document = parse_document(data)
        plan = read_plan(document)
    except DocumentError:
        return
    require_same_plan(plan, read_plan(parse_document(canonical_bytes(document))))


def require_same_challenge(document: object, again: object) -> None:
    """Require a document of a planted challenge to say one thing, whatever its layout is.

    Parameters
    ----------
    document : object
        What was read from the document as it was received.
    again : object
        What was read from its canonical form.

    Raises
    ------
    AssertionError
        When the two differ.
    """
    if document != again:
        raise AssertionError("the canonical form of a challenge says something else")


def check_challenge(data: bytes) -> None:
    """Require each reader of a planted challenge to refuse a document by name, or to read it twice alike.

    Any other exception passes through, so the engine reports it as a finding. That includes a
    refusal of the canonical form.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    for read in (read_draft, read_set, read_key, read_answers):
        try:
            document = parse_document(data)
            found = read(document)
        except DocumentError:
            continue
        require_same_challenge(found, read(parse_document(canonical_bytes(document))))


def require_same_boundary(plan: BoundaryPlan, again: BoundaryPlan) -> None:
    """Require the plan of a boundary study to say one thing, whatever its layout is.

    Parameters
    ----------
    plan : BoundaryPlan
        The plan as it was received.
    again : BoundaryPlan
        The plan in its canonical form.

    Raises
    ------
    AssertionError
        When the two differ.
    """
    if plan != again:
        raise AssertionError("a boundary is read differently in its canonical form")


def check_boundary(data: bytes) -> None:
    """Require the plan of a boundary study to be refused by name, or to be read twice alike.

    Any other exception passes through, so the engine reports it as a finding. That includes a
    refusal of the canonical form.

    Parameters
    ----------
    data : bytes
        One document, of any content.
    """
    try:
        document = parse_document(data)
        plan = read_boundary_plan(document)
    except DocumentError:
        return
    require_same_boundary(plan, read_boundary_plan(parse_document(canonical_bytes(document))))


def write_seeds(cases: Path, archive: Path) -> int:
    """Write the JSON files of the wheel check into the archive that the engine starts from.

    Parameters
    ----------
    cases : Path
        The cases of the wheel check, each with the files of its folder.
    archive : Path
        The archive, which must not exist.

    Returns
    -------
    int
        The number of different documents.
    """
    listed = json.loads(cases.read_bytes())["cases"]
    texts = {
        text for case in listed for name, text in case["files"].items() if name.endswith(".json")
    }
    with zipfile.ZipFile(archive, "x") as target:
        for number, text in enumerate(sorted(texts)):
            target.writestr(f"{number}.json", text)
    return len(texts)
