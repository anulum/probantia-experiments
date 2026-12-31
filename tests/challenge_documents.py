# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — documents of planted challenges
"""Build the documents of a planted challenge for the tests.

The files are made up for the tests and no check reads them; what a check said about them is written
down by each test. Every class has seven recipes. At a share of one half and a level of 0.05 seven
right ones hold, none fails, and everything between is undecided.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from probantia_experiments.challenge import seal

SCHEMA = "probantia_experiments.planted_challenge_"
CLASSES = ("swapped_sign", "wrong_unit")
RECIPES = 7
RULE: dict[str, Any] = {
    "alpha": "0.05",
    "maximum_false_alarms": "0.5",
    "minimum_noticed": dict.fromkeys(CLASSES, "0.5"),
}
#: The recipe that makes two files.
TWICE = "wrong_unit-0"


def draft(recipes: int = RECIPES) -> Any:
    """Return a draft with so many recipes of each class and as many without a defect."""
    files = [
        {
            "file": f"{defect or 'sound'}-{at}.json",
            "recipe": f"{defect or 'sound'}-{at}",
            "defect": defect,
        }
        for defect in (None, *CLASSES)
        for at in range(recipes)
    ]
    files.append({"file": "again.json", "recipe": TWICE, "defect": "wrong_unit"})
    return {
        "schema_id": f"{SCHEMA}draft.v1",
        "name": "synthetic-challenge",
        "subject": {"name": "made-up-check", "sha256": "a" * 64},
        "planter": "planter",
        "realiser": "realiser",
        "rule": RULE,
        "files": files,
    }


def encoded(document: Any) -> bytes:
    """Return a document as a person would write it, not in its canonical form."""
    return (json.dumps(document, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def written(folder: Path, document: Any) -> tuple[Path, Path]:
    """Write a draft and the files that it names; the bytes of each file are its name."""
    files = folder / "files"
    files.mkdir()
    for entry in document["files"]:
        (files / entry["file"]).write_text(entry["file"], encoding="utf-8")
    path = folder / "draft.json"
    path.write_bytes(encoded(document))
    return path, files


@dataclass(frozen=True)
class Sealed:
    """A sealed challenge and what is known about its cases without reading the key."""

    folder: Path
    set_sha256: str
    recipes: Mapping[str, str]
    defects: Mapping[str, str | None]

    @property
    def planted(self) -> Path:
        """Return the set."""
        return self.folder / "bundle/set.json"

    @property
    def key(self) -> Path:
        """Return the key."""
        return self.folder / "key.json"

    def answers(self, wrong: Mapping[str, str] | None = None, runner: str = "runner") -> Any:
        """Return right answers, but for the recipes that are given with another answer."""
        other = {} if wrong is None else wrong
        said = {
            case: other.get(recipe, "accepted" if self.defects[case] is None else "refused")
            for case, recipe in self.recipes.items()
        }
        return {
            "schema_id": f"{SCHEMA}answers.v1",
            "set_sha256": self.set_sha256,
            "runner": runner,
            "answers": [{"sha256": case, "answer": answer} for case, answer in said.items()],
        }


def sealed(folder: Path, document: Any = None) -> Sealed:
    """Seal a draft in the folder and return the challenge."""
    stated = draft() if document is None else document
    path, files = written(folder, stated)
    digest = seal(path, files, folder / "sealed")
    cases = {hashlib.sha256(entry["file"].encode()).hexdigest(): entry for entry in stated["files"]}
    return Sealed(
        folder / "sealed",
        digest,
        {case: entry["recipe"] for case, entry in cases.items()},
        {case: entry["defect"] for case, entry in cases.items()},
    )
