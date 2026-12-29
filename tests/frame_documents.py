# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — sealed frames for tests
"""Write a plan and a sealed frame as an author does."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

#: The one document of the plan that every frame here lists.
PLAN = b"# Plan\n\nThree blocks, one comparison.\n"


def content(**changes: Any) -> dict[str, Any]:
    """Return the content of a valid frame, with some members changed."""
    listed = [{"name": "plan.md", "sha256": hashlib.sha256(PLAN).hexdigest()}]
    frame: dict[str, Any] = {
        "format": "sealed-frame-1",
        "experiment": "tones",
        "author": "a.writer",
        "documents": listed,
        "network": False,
        "randomness": None,
    }
    return frame | changes


def write(folder: Path, frame: object, name: str = "frame.json") -> tuple[Path, str]:
    """Write a frame beside its plan and return its path and the digest of its bytes."""
    data = frame if isinstance(frame, bytes) else json.dumps(frame, indent=1).encode()
    (folder / "plan.md").write_bytes(PLAN)
    (folder / name).write_bytes(data)
    return folder / name, hashlib.sha256(data).hexdigest()


def seal(folder: Path, name: str = "frame.json", **changes: Any) -> tuple[Path, str]:
    """Write a valid frame, with some members changed, and return its path and its digest."""
    return write(folder, content(**changes), name)
