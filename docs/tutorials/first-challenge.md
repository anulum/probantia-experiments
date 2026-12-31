<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — tutorial of a first challenge
-->

# Find out what a check notices

This page takes a few minutes. It plants defects in small files, seals them, lets a check answer and opens the key. The check and the files are made up. The checks of the repository run every example on this page and compare its output. The [challenge reference](../api/challenge.md) defines every word.

Install the package as the [first tutorial](first-report.md) says.

## The check

The check reads a file with a temperature and a unit. It is meant to refuse a temperature below absolute zero and a unit that it does not know. It has a mistake that nobody has seen yet:

```pycon
>>> import json
>>> def refuses(data):
...     reading = json.loads(data)
...     lowest = {"K": 0.0, "C": -273.15}
...     if reading["unit"] not in lowest:
...         return True
...     return reading["value"] < 0 and reading["unit"] == "K"

```

## Plant the defects

Somebody else writes the files. Five have no defect, five have an unknown unit, and five have a temperature below absolute zero. Each comes from a recipe of its own.

```pycon
>>> from pathlib import Path
>>> from tempfile import TemporaryDirectory
>>> keep = TemporaryDirectory()
>>> folder = Path(keep.name)
>>> files = folder / "files"
>>> files.mkdir()
>>> readings = {
...     None: [(293.0, "K"), (4.2, "K"), (0.5, "K"), (21.0, "C"), (-40.0, "C")],
...     "unknown_unit": [(1.0, "k"), (2.0, "c"), (3.0, "kelvin"), (4.0, ""), (5.0, "R")],
...     "below_zero": [(-1.0, "K"), (-0.01, "K"), (-300.0, "K"), (-274.0, "C"), (-500.0, "C")],
... }
>>> listed = []
>>> for defect, made in readings.items():
...     for number, (value, unit) in enumerate(made):
...         name = f"{defect or 'sound'}-{number}"
...         _ = (files / name).write_text(json.dumps({"value": value, "unit": unit}))
...         listed.append({"file": name, "recipe": name, "defect": defect})

```

The rule is fixed now. More than half of the recipes of each class have to be noticed, and fewer than half of the sound ones may be refused, at a level of 0.05. These are the smallest numbers with which a class can hold; a real rule would ask for more.

```pycon
>>> draft = {
...     "schema_id": "probantia_experiments.planted_challenge_draft.v1",
...     "name": "temperatures",
...     "subject": {"name": "made-up-check", "sha256": "a" * 64},
...     "planter": "ada",
...     "realiser": "ada",
...     "rule": {
...         "alpha": "0.05",
...         "minimum_noticed": {"unknown_unit": "0.5", "below_zero": "0.5"},
...         "maximum_false_alarms": "0.5",
...     },
...     "files": listed,
... }
>>> _ = (folder / "draft.json").write_text(json.dumps(draft))
>>> from probantia_experiments.challenge import check, score, seal
>>> sealed = folder / "sealed"
>>> planted = seal(folder / "draft.json", files, sealed)
>>> sorted(entry.name for entry in sealed.iterdir())
['bundle', 'key.json']

```

## Let the check answer

Only the bundle is handed over. Its files have no other name than their digest. Whoever receives it holds the files against the set first, and then asks the check about each of them:

```pycon
>>> bundle = sealed / "bundle"
>>> check(bundle) == planted
True
>>> answers = {
...     "schema_id": "probantia_experiments.planted_challenge_answers.v1",
...     "set_sha256": planted,
...     "runner": "grace",
...     "answers": [
...         {
...             "sha256": case.name,
...             "answer": "refused" if refuses(case.read_bytes()) else "accepted",
...         }
...         for case in sorted((bundle / "cases").iterdir())
...     ],
... }
>>> _ = (folder / "answers.json").write_text(json.dumps(answers))

```

## Open the key

Now the key may be opened:

```pycon
>>> found = score(bundle / "set.json", sealed / "key.json", folder / "answers.json")
>>> found["outcome"], found["separate_runner"]
('undecided', True)
>>> for name, entry in sorted(found["classes"].items()):
...     print(name, entry["finding"], entry["right"], "of", entry["recipes"], entry["wrong"])
below_zero undecided 3 of 5 ['below_zero-3', 'below_zero-4']
unknown_unit held 5 of 5 []
>>> found["without_defect"]["finding"]
'held'

```

The check knows its units and raises no false alarm. For temperatures below absolute zero nothing is decided, and the two recipes that it missed show why: it looks at kelvins only. That can be repaired. The files are known now, so the repaired check needs a new challenge.

```pycon
>>> keep.cleanup()

```

## The same by the command

```text
probantia-experiments challenge seal draft.json files sealed
probantia-experiments challenge check sealed/bundle
probantia-experiments challenge score sealed/bundle/set.json sealed/key.json answers.json
```

Each prints one JSON report. The score exits with zero whatever its outcome is, because a check that failed is a result and no error of the command.
