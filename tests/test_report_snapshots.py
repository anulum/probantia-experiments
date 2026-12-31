# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — snapshots of the command's reports
"""Compare every report of the command with its recorded text.

The recorded texts are in ``tests/__snapshots__``. A deliberate change of a report renews them with
``pytest tests/test_report_snapshots.py --snapshot-update``; the difference is then part of the reviewed change.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from syrupy.assertion import SnapshotAssertion

from improvement_documents import SOUND, cohort, encode
from probantia_experiments import __version__
from probantia_experiments.command import main


@pytest.mark.parametrize(
    "arguments",
    [
        ["--help"],
        ["describe"],
        ["describe", "--help"],
        ["describe", "now"],
        ["improvement", "--help"],
        ["improvement", "score"],
        ["study", "--help"],
        ["study", "ask"],
        ["challenge", "--help"],
        ["challenge", "score"],
        ["boundary", "--help"],
        ["boundary", "score", "no-such-plan.json", "no-such-folder"],
        ["unknown"],
    ],
    ids=" ".join,
)
def test_the_report_is_the_recorded_one(arguments: list[str], snapshot: SnapshotAssertion) -> None:
    """Print exactly the recorded text and exit code; the version is the one part left open."""
    stream = io.StringIO()
    code = main(arguments, output=stream)
    text = stream.getvalue().replace(f'"{__version__}"', '"VERSION"')
    assert f"exit {code}\n{text}" == snapshot


@pytest.mark.parametrize(
    "document", [SOUND, cohort([]), {"schema_id": "other"}], ids=["sound", "empty", "refused"]
)
def test_the_score_is_the_recorded_one(
    document: object, tmp_path: Path, snapshot: SnapshotAssertion
) -> None:
    """Print exactly the recorded score; only the environment that computed it is left open."""
    path = tmp_path / "cohort.json"
    path.write_bytes(encode(document))
    stream = io.StringIO()
    code = main(["improvement", "score", str(path)], output=stream)
    text = re.sub(
        r'"numeric_environment": \{[^}]*\}', '"numeric_environment": "ANY"', stream.getvalue()
    )
    assert f"exit {code}\n{text}" == snapshot
