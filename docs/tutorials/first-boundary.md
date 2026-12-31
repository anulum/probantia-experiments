<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — tutorial of a first boundary study
-->

# A first boundary study

This page takes about ten minutes. A model replaces a simulator, and its report says where that works. The study fixes the report first, then compares it with what happened at points that nobody had used. The checks run every example on this page and compare its output.

## The simulator and the model

A tank fills, leaks a little and is emptied as soon as it is full. That is the event, and it sets the level back to zero. The pump gives at most four units, whatever is asked of it.

```pycon
>>> def simulated(inflow):
...     level = 0.0
...     for _ in range(40):
...         level += 0.1 * min(inflow, 4.0) - 0.05 * level
...         full = level >= 1.0
...         level = 0.0 if full else level
...         yield level, full

```

The model has learned the tank from inflows up to four. It never met the limit of the pump, so it knows nothing about it.

```pycon
>>> def learned(inflow):
...     level = 0.0
...     for _ in range(40):
...         level += 0.1 * inflow - 0.05 * level
...         full = level >= 1.0
...         level = 0.0 if full else level
...         yield level, full

```

## Freeze the plan

The report of the model says: it holds up to four, and beyond it does not. Each held-out inflow becomes a point with this prediction. The plan names the scorer that will decide, so no other one can.

```pycon
>>> import io
>>> import json
>>> import tempfile
>>> from pathlib import Path
>>> from probantia_experiments.command import main
>>> folder = tempfile.TemporaryDirectory()
>>> here = Path(folder.name)
>>> def boundary(*arguments):
...     output = io.StringIO()
...     code = main(["boundary", *map(str, arguments)], output=output)
...     return code, json.loads(output.getvalue())
>>> code, report = boundary("scorer")
>>> inflows = {"in-1": 1.5, "in-2": 3.5, "out-1": 5.0, "out-2": 8.0}
>>> plan = {
...     "schema_id": "probantia_experiments.boundary_plan.v1",
...     "name": "tank",
...     "earlier_freeze_sha256s": [],
...     "scorer_sha256": report["scorer_sha256"],
...     "steps": 40,
...     "channels": [{"name": "level", "limit": "0.05", "replay_atol": "1e-12"}],
...     "event": {"channel": "level", "reset": "0", "peak": "1", "greatest_shift": 1},
...     "replay_rtol": "1e-12",
...     "points": [
...         {
...             "name": name,
...             "region": "inside" if inflow <= 4 else "outside",
...             "prediction": "pass" if inflow <= 4 else "fail",
...         }
...         for name, inflow in inflows.items()
...     ],
...     "required_inside_passes": 2,
... }
>>> _ = (here / "plan.json").write_text(json.dumps(plan))
>>> code, report = boundary("declare", here / "plan.json")
>>> code, report["declaration"]["outcome_words"]
(0, ['supported', 'not_supported', 'undecided'])

```

## Lay the results

Each trajectory becomes a file: for every step the level as eight bytes and the event as one. `attempts.json` says what became of every point. The model and its report have a digest of their own; here both are invented.

```pycon
>>> import hashlib
>>> import struct
>>> def packed(trajectory):
...     return b"".join(struct.pack("<dB", level, full) for level, full in trajectory)
>>> def lay(place, rollouts):
...     points = []
...     for name, inflow in inflows.items():
...         entry = {"name": name}
...         for kind, data in (
...             ("reference", packed(simulated(inflow))), ("rollout", rollouts.get(name)),
...         ):
...             (place / kind).mkdir(parents=True, exist_ok=True)
...             if data is None:
...                 entry[kind] = {"state": "not_acquired", "sha256": None}
...                 continue
...             _ = (place / kind / name).write_bytes(data)
...             entry[kind] = {"state": "complete", "sha256": hashlib.sha256(data).hexdigest()}
...         points.append(entry)
...     attempts = {
...         "schema_id": "probantia_experiments.boundary_attempts.v1",
...         "model_sha256": hashlib.sha256(b"the model").hexdigest(),
...         "report_sha256": hashlib.sha256(b"its report").hexdigest(),
...         "points": points,
...     }
...     _ = (place / "attempts.json").write_text(json.dumps(attempts))
...     return place
>>> rollouts = {name: packed(learned(inflow)) for name, inflow in inflows.items()}
>>> results = lay(here / "results", rollouts)

```

## Ask

```pycon
>>> code, report = boundary("ask", here / "plan.json", results)
>>> code, report["status"], report["outcome"]["word"]
(0, 'accepted', 'supported')

```

The boundary is supported: the model held where the report said so, and failed where it said so. `score` shows why.

```pycon
>>> code, report = boundary("score", here / "plan.json", results)
>>> report["boundary"], report["inside"], report["outside"]
('supported', 'supported', 'supported')
>>> for point in report["points"]:
...     print(point["name"], point["prediction"], point["result"], point["failed"])
in-1 pass pass []
in-2 pass pass []
out-1 fail fail ['error of level']
out-2 fail fail ['error of level', 'number of events']

```

## See what a gap does

Nobody ran the model at the last point. The predictions that were tested all came true, and still the boundary is not supported, because one was never tested.

```pycon
>>> del rollouts["out-2"]
>>> code, report = boundary("score", here / "plan.json", lay(here / "gap", rollouts))
>>> report["boundary"], report["outside"], report["table"]["outside"]["fail"]
('undecided', 'undecided', {'fail': 1, 'pass': 0, 'unavailable': 1})

```

One wrong prediction is enough for the opposite answer, whatever is missing:

```pycon
>>> rollouts["out-1"] = packed(simulated(5.0))
>>> code, report = boundary("score", here / "plan.json", lay(here / "wrong", rollouts))
>>> report["boundary"], report["outside"]
('not_supported', 'not_supported')

```

## Change a file afterwards

```pycon
>>> with (results / "rollout" / "in-1").open("r+b") as file:
...     _ = file.write(struct.pack("<d", 0.5))
>>> boundary("score", here / "plan.json", results)
(5, {'ground': 'other_bytes', 'status': 'refused'})
>>> folder.cleanup()

```

The [reference](../api/boundary.md) has every rule, every ground and what a supported boundary does not show.
