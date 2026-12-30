<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — tutorial of a first study
-->

# Hold results against a frozen plan

This page takes a few minutes. It freezes a small plan, asks whether results hold against it, shows what happens to results that depart from it and compares two results. The values are synthetic, and no study like this one has run. The checks run every example on this page and compare its output. The [study reference](../api/study.md) defines every word.

Install the package as the [first tutorial](first-report.md) says. The page on [a first score](first-score.md) explains the rule and the cohort document that are used here.

## Freeze a plan

A model will be compared with three alternatives on four days. On each day two blocks of questions are asked. Before the first day the plan states the rule of the decision, every block, and the reasons for which a block may be left out. It also names the scorer that will decide, by the digest that `probantia-experiments study scorer` prints.

```pycon
>>> import json
>>> from probantia_experiments.study import ImprovementStudy, scorer_sha256
>>> rule = {
...     "unit": "bits_per_question",
...     "margin": "0.03",
...     "alpha": "0.05",
...     "interval_level": "0.95",
...     "maximum_width": "0.2",
...     "minimum_epochs": 3,
...     "minimum_eligible_blocks": 1,
...     "alternatives": ["constant", "trend", "last_value"],
...     "arms": ["short", "long"],
... }
>>> plan = {
...     "schema_id": "probantia_experiments.improvement_plan.v1",
...     "name": "four-days",
...     "earlier_freeze_sha256s": [],
...     "registration_sha256": "1" * 64,
...     "planning_sha256": "2" * 64,
...     "scorer_sha256": scorer_sha256(),
...     "rule": rule,
...     "epochs": [
...         {"epoch_id": f"day-{day}", "block_ids": ["morning", "evening"]}
...         for day in (1, 2, 3, 4)
...     ],
...     "exclusions": [
...         {"reason": "reading_failed", "state": "missing"},
...         {"reason": "no_forecast", "state": "abstained"},
...     ],
... }
>>> study = ImprovementStudy(json.dumps(plan).encode())

```

The study says about itself what a check needs to know. Its last freeze is the digest of the plan, so the plan cannot change without a trace in every answer that names it:

```pycon
>>> declared = study.declaration
>>> declared.name, len(declared.units), len(declared.freeze_sha256s)
('four-days', 8, 1)
>>> declared.units[0]
PlannedUnit(name='day-1/morning', parent='day-1')

```

## Ask about results

The results are a folder with the cohort document. On the third evening the answers could not be read, which the plan foresaw. These functions write a cohort and put it into a folder:

```pycon
>>> import tempfile
>>> from pathlib import Path
>>> from probantia_admission.adapter import bundle_at
>>> def block(name, gain):
...     by_arm = {"short": gain, "long": gain}
...     return {
...         "block_id": name,
...         "excluded_for": None,
...         "improvements": {name: by_arm for name in rule["alternatives"]},
...         "samples": None,
...     }
...
>>> def left_out(name, reason):
...     return {
...         "block_id": name,
...         "excluded_for": reason,
...         "improvements": None,
...         "samples": None,
...     }
...
>>> days = [
...     [block("morning", "0.12"), block("evening", "0.10")],
...     [block("morning", "0.11"), block("evening", "0.13")],
...     [block("morning", "0.14"), left_out("evening", "reading_failed")],
...     [block("morning", "0.10"), block("evening", "0.11")],
... ]
>>> place = tempfile.TemporaryDirectory()
>>> def results(name, days, rule=rule):
...     cohort = {
...         "schema_id": "probantia_experiments.improvement_cohort.v1",
...         "registration_sha256": "1" * 64,
...         "planning_sha256": "2" * 64,
...         "enrolment_complete": True,
...         "rule": rule,
...         "epochs": [
...             {"epoch_id": f"day-{number}", "blocks": blocks}
...             for number, blocks in enumerate(days, start=1)
...         ],
...     }
...     folder = Path(place.name) / name
...     folder.mkdir()
...     _ = (folder / "cohort.json").write_text(json.dumps(cohort), encoding="utf-8")
...     return bundle_at(folder)
...

```

The study accounts for every planned block and gives the outcome of the score:

```pycon
>>> first = results("first", days)
>>> inspection = study.inspect(first)
>>> [unit.state for unit in inspection.units]
['scored', 'scored', 'scored', 'scored', 'scored', 'missing', 'scored', 'scored']
>>> inspection.units[5]
UnitState(unit='day-3/evening', state='missing', reason='reading_failed')
>>> study.outcome(first).word
'practically_established'

```

## See results that depart from the plan

A block that is dropped without a word, a reason that nobody planned and a margin that became smaller are refused, each on its own ground. Nothing is said about their outcome:

```pycon
>>> dropped = [days[0][:1], *days[1:]]
>>> study.inspect(results("dropped", dropped)).ground
'unaccounted_unit'
>>> renamed = [[days[0][0], left_out("evening", "unwelcome")], *days[1:]]
>>> study.inspect(results("renamed", renamed)).ground
'unknown_exclusion'
>>> easier = results("easier", days, rule={**rule, "margin": "0.01"})
>>> study.inspect(easier).ground, study.outcome(easier)
('another_rule', None)

```

## Compare a repetition

Somebody repeats the evaluation and gets a slightly different number for one block. The decisions are the same, so the results agree; the numbers that differ are reported:

```pycon
>>> repeated = results("repeated", [[block("morning", "0.121"), days[0][1]], *days[1:]])
>>> comparison = study.compare(first, repeated)
>>> comparison.result, comparison.deciding
('agrees', ())
>>> comparison.reported[0]
'primary.components.constant.mean: "0.11875" and "0.118875"'

```

Results that lose the improvement do not agree. Every decision that is not the same is named, the outcome among them:

```pycon
>>> lost = results("lost", [[block("morning", "-0.4"), days[0][1]], *days[1:]])
>>> comparison = study.compare(first, lost)
>>> comparison.result
'differs'
>>> [line for line in comparison.deciding if line.startswith("primary.outcome")]
['primary.outcome: "practically_established" and "insufficient_precision"']
>>> place.cleanup()

```

The command does the same with files: `probantia-experiments study declare plan.json`, `study ask plan.json results` and `study compare plan.json first second`.

An accepted result follows the plan. That the plan is older than the values is another question, which this study cannot answer. Before you rely on one, read [what a study does not show](../api/study.md#what-a-study-does-not-show).
