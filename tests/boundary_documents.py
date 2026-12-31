# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — a small boundary study for the tests
"""Lay a small study of a predicted boundary: its plan, its trajectories and its results."""

from __future__ import annotations

import copy
import hashlib
import json
import struct
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from probantia_experiments.study import scorer_sha256

type Document = dict[str, Any]
type Packet = tuple[float, float, int]

STEPS = 8
RESET, PEAK = -70.6, 20.0


def digest(text: str) -> str:
    """Return a digest that stands for something nobody made."""
    return hashlib.sha256(text.encode()).hexdigest()


def plan(**changes: Any) -> Document:
    """Return the plan of a study with two points inside and two outside."""
    points = [
        {"name": name, "region": region, "prediction": prediction}
        for name, region, prediction in (
            ("in-1", "inside", "pass"),
            ("in-2", "inside", "pass"),
            ("out-1", "outside", "fail"),
            ("out-2", "outside", "fail"),
        )
    ]
    return {
        "schema_id": "probantia_experiments.boundary_plan.v1",
        "name": "small-boundary",
        "earlier_freeze_sha256s": [digest("outline")],
        "scorer_sha256": scorer_sha256(),
        "steps": STEPS,
        "channels": [
            {"name": "v", "limit": "2", "replay_atol": "1e-9"},
            {"name": "w", "limit": "0.5", "replay_atol": "1e-8"},
        ],
        "event": {"channel": "v", "reset": "-70.6", "peak": "20", "greatest_shift": 1},
        "replay_rtol": "1e-10",
        "points": points,
        "required_inside_passes": 2,
        **changes,
    }


def reference() -> list[Packet]:
    """Return a sound trajectory with events at the steps 2 and 6."""
    level = [-60.0, -40.0, RESET, -60.0, -50.0, -30.0, RESET, -65.0]
    return [(v, float(at), int(at in (2, 6))) for at, v in enumerate(level)]


def moved(by: float, channel: int = 0) -> list[Packet]:
    """Return the reference with one channel moved, except at an event."""
    made = []
    for v, w, event in reference():
        numbers = [v, w]
        if not event or channel:
            numbers[channel] += by
        made.append((numbers[0], numbers[1], event))
    return made


def packed(packets: Sequence[Packet]) -> bytes:
    """Return the bytes of a trajectory."""
    return b"".join(struct.pack("<ddB", *packet) for packet in packets)


#: A rollout that nobody would take for the reference.
WRONG = moved(9.0)


def lay(folder: Path, files: Mapping[str, bytes | None], **states: str) -> Path:
    """Write results: the reference and the rollout of every point, by the names of their files.

    A file that is not given is the reference inside and a wrong rollout outside. ``None`` stands
    for one that nobody acquired. A state is ``complete`` where no other is given.
    """
    points = []
    for name in ("in-1", "in-2", "out-1", "out-2"):
        entry: Document = {"name": name}
        for kind in ("reference", "rollout"):
            usual = WRONG if kind == "rollout" and name.startswith("out") else reference()
            data = files.get(f"{kind}/{name}", packed(usual))
            state = "not_acquired" if data is None else states.get(name, "complete")
            entry[kind] = {
                "state": state if kind == "rollout" or data is None else "complete",
                "sha256": None if data is None else hashlib.sha256(data).hexdigest(),
            }
            if data is not None:
                (folder / kind).mkdir(parents=True, exist_ok=True)
                (folder / kind / name).write_bytes(data)
        points.append(entry)
    document = {
        "schema_id": "probantia_experiments.boundary_attempts.v1",
        "model_sha256": digest("weights"),
        "report_sha256": digest("report"),
        "points": points,
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "attempts.json").write_text(json.dumps(document), encoding="utf-8")
    return folder


def changed(document: Document, place: Sequence[str | int], value: Any) -> Document:
    """Return a copy with one value changed."""
    made = copy.deepcopy(document)
    inner: Any = made
    for step in place[:-1]:
        inner = inner[step]
    inner[place[-1]] = value
    return made
