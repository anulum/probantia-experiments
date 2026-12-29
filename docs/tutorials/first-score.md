<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — tutorial of a first score
-->

# Score a first cohort

This page takes a few minutes. It writes a small cohort of paired improvements, scores it, looks behind the outcome and shows how an altered score is found. The values are synthetic. The checks run every example on this page and compare its output. The [improvement reference](../api/improvement.md) defines every word and number.

Install the package as the [first tutorial](first-report.md) says.

## Write a cohort

A model forecasts how questions will be answered, and is compared with three alternatives: one that always states the same rate, one that follows the trend and one that repeats the last value. The unit is the gain in log-likelihood per question, in bits. On each of four days, the epochs, two blocks of questions were asked, each with short and long questions, the arms.

The rule was frozen before the first day. An improvement of 0.03 matters, at least four epochs are needed, and an interval wider than 0.2 is too uncertain.

```pycon
>>> rule = {
...     "unit": "bits_per_question",
...     "margin": "0.03",
...     "alpha": "0.05",
...     "interval_level": "0.95",
...     "maximum_width": "0.2",
...     "minimum_epochs": 4,
...     "minimum_eligible_blocks": 1,
...     "alternatives": ["constant", "trend", "last_value"],
...     "arms": ["short", "long"],
... }

```

Each value is the mean gain over all questions of one arm, which was taken before the document is written. Numbers travel as text, so that nothing is rounded on the way. This function writes one block; the model gains less over the last value than over the other two alternatives:

```pycon
>>> from decimal import Decimal
>>> def block(name, short, long):
...     def gains(share):
...         return {
...             "short": str(Decimal(short) * share),
...             "long": str(Decimal(long) * share),
...         }
...
...     return {
...         "block_id": name,
...         "excluded_for": None,
...         "improvements": {
...             "constant": gains(Decimal(1)),
...             "trend": gains(Decimal(1)),
...             "last_value": gains(Decimal("0.8")),
...         },
...         "samples": {"short": 240, "long": 80},
...     }

```

The answers of the second block of the third day could not be read. The block stays in the document with its reason:

```pycon
>>> lost = {
...     "block_id": "block-2",
...     "excluded_for": "reading_failed",
...     "improvements": None,
...     "samples": None,
... }
>>> epochs = [
...     [block("block-1", "0.12", "0.09"), block("block-2", "0.11", "0.10")],
...     [block("block-1", "0.10", "0.10"), block("block-2", "0.13", "0.08")],
...     [block("block-1", "0.14", "0.09"), lost],
...     [block("block-1", "0.11", "0.09"), block("block-2", "0.10", "0.12")],
... ]
>>> cohort = {
...     "schema_id": "probantia_experiments.improvement_cohort.v1",
...     "registration_sha256": "1" * 64,
...     "planning_sha256": "2" * 64,
...     "enrolment_complete": True,
...     "rule": rule,
...     "epochs": [
...         {"epoch_id": f"epoch-{number}", "blocks": blocks}
...         for number, blocks in enumerate(epochs, start=1)
...     ],
... }

```

## Score it

The function `score` takes the document as bytes. The command `probantia-experiments improvement score cohort.json` does the same with a file and prints one line of JSON.

```pycon
>>> import json
>>> from probantia_experiments.improvement import score
>>> scored = score(json.dumps(cohort).encode())
>>> primary = scored["primary"]
>>> primary["outcome"]
'practically_established'

```

The outcome rests on the lowest of three bounds. Each of them has to be above the margin of 0.03:

```pycon
>>> for name, component in primary["components"].items():
...     print(name, component["display"]["mean"], component["display"]["lower_bound"])
constant 0.106875 0.100352194974
trend 0.106875 0.100352194974
last_value 0.0855 0.0802817559793

```

There were seven eligible blocks with two arms each. The unit is still the epoch, so there are three degrees of freedom:

```pycon
>>> primary["inference"]
{'unit': 'epoch', 'k': 4, 'degrees_of_freedom': 3}
>>> primary["excluded"]["blocks"]
[{'epoch_id': 'epoch-3', 'block_id': 'block-2', 'reason': 'reading_failed'}]

```

## See what decides

Without the fourth epoch the same values support no decision. The conditions behind the outcome stay visible: the bounds would still be above the margin.

```pycon
>>> shorter = {**cohort, "epochs": cohort["epochs"][:3]}
>>> primary = score(json.dumps(shorter).encode())["primary"]
>>> primary["outcome"]
'insufficient_support'
>>> primary["conditions"]["every_lower_bound_above_margin"]
True

```

## Check a score that somebody hands over

A score is checked by computing it again. The function `differences` names every place that is not as computed. The command is `probantia-experiments improvement verify score.json cohort.json`; it exits with 5 when something differs.

```pycon
>>> import io
>>> import tempfile
>>> from pathlib import Path
>>> from probantia_experiments.command import main
>>> from probantia_experiments.improvement import differences
>>> with tempfile.TemporaryDirectory() as folder:
...     path = Path(folder) / "cohort.json"
...     _ = path.write_text(json.dumps(cohort), encoding="utf-8")
...     printed = io.StringIO()
...     main(["improvement", "score", str(path)], output=printed)
0
>>> record = printed.getvalue().encode()
>>> differences(record, json.dumps(cohort).encode())
()
>>> altered = record.replace(b'"reading_failed"', b'"too_low"')
>>> differences(altered, json.dumps(cohort).encode())
(Difference(code='exclusions_inconsistent', place='primary.excluded.blocks'),)

```

## See a refusal

A document that breaks its form is refused with a fixed code and the place, before anything is computed. Here a value stands as a number and could have been rounded by whoever wrote it:

```pycon
>>> from probantia_experiments.refusal import DocumentError
>>> cohort["rule"]["margin"] = 0.03
>>> try:
...     score(json.dumps(cohort).encode())
... except DocumentError as refused:
...     print(refused)
float_not_allowed: exact non-integers travel as decimal strings

```

A score takes the values of its document as stated. It does not prove that the measurements behind them were paired or that the days are independent. Before you rely on one, read [what a score does not show](../api/improvement.md#what-a-score-does-not-show).
