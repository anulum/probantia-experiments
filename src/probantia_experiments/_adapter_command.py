# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — commands that every study has
"""Print what a study says about itself, about results, and about a second set of results."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import TextIO

from probantia_admission.adapter import (
    Adapter,
    Bundle,
    Comparison,
    Declaration,
    Inspection,
    Outcome,
    answer_bytes,
    bundle_at,
)
from probantia_admission.payload import RecordError

from probantia_experiments._command_report import named_file, report
from probantia_experiments._installed_scorer import installed_scorer
from probantia_experiments._new_files import write_new
from probantia_experiments._strict_json import JsonValue
from probantia_experiments.refusal import DocumentError


def answer_document(answer: Declaration | Inspection | Outcome | Comparison | None) -> JsonValue:
    """Return an answer as its document has it."""
    if answer is None:
        return None
    document: JsonValue = json.loads(answer_bytes(answer))
    return document


def state_scorer(output: TextIO, file: str | None = None) -> int:
    """Print the digest of the installed scorer, and write its document into a new file if asked."""
    document = installed_scorer()
    if file is not None:
        with named_file("FILE"):
            write_new(Path(file), document)
    return report(output, {"status": "stated", "scorer_sha256": sha256(document).hexdigest()}, 0)


def folder_bundle(folder: Path) -> Bundle:
    try:
        return bundle_at(folder)
    except RecordError as error:
        raise DocumentError("not_regular_file", error.detail) from None


def declare(output: TextIO, study: Adapter) -> int:
    return report(
        output, {"status": "declared", "declaration": answer_document(study.declaration)}, 0
    )


def ask(output: TextIO, study: Adapter, folder: Path) -> int:
    with named_file("FOLDER"):
        bundle = folder_bundle(folder)
        inspection, outcome = study.inspect(bundle), study.outcome(bundle)
    content = {"inspection": answer_document(inspection), "outcome": answer_document(outcome)}
    if inspection.ground is None:
        return report(output, {"status": "accepted", **content}, 0)
    return report(output, {"status": "refused", **content}, 5)


def compare(output: TextIO, study: Adapter, first: Path, second: Path) -> int:
    with named_file("FIRST"):
        one = folder_bundle(first)
    with named_file("SECOND"):
        two = folder_bundle(second)
    with named_file("FIRST or SECOND"):
        comparison = study.compare(one, two)
    content = {"status": comparison.result, "comparison": answer_document(comparison)}
    return report(output, content, 0 if comparison.result == "agrees" else 5)
