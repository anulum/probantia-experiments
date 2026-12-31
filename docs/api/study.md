<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — study reference
-->

# Improvement study

The [improvement score](improvement.md) takes three things as stated: that its rule was fixed before the values were known, that every enrolled epoch is listed, and why a block was left out. A study holds the results behind a score against a plan that was frozen before them. It refuses results that depart from the plan and lets the score decide about the others.

```text
probantia-experiments study scorer [FILE]
probantia-experiments study declare PLAN
probantia-experiments study ask PLAN FOLDER
probantia-experiments study compare PLAN FIRST SECOND
```

`scorer` prints the digest of the installed scorer, which a plan has to name. `declare` checks a plan and prints what the study says about itself. `ask` says whether results hold against the plan, what became of every planned block and which outcome the results have. `compare` says whether second results agree with the first. The [tutorial](../tutorials/first-study.md) goes through all four. All plans and results on these pages and in the tests are synthetic; no study has run.

The answers are those of the adapter protocol of Probantia Admission. Whoever asks through that protocol needs to know nothing about blocks, epochs or scores.

## The plan

The plan is strict JSON of at most 16 MiB in the closed form of the schema `probantia_experiments.improvement_plan.v1`, which the package ships as `schemas/improvement_plan.v1.schema.json`. It is written and frozen before the first value is known.

| Member | Content |
| --- | --- |
| `schema_id` | `probantia_experiments.improvement_plan.v1`. |
| `name` | The name of the study: at most 64 letters, digits, points, underscores and hyphens, the first a letter or a digit. |
| `earlier_freeze_sha256s` | The digests of up to 64 earlier freezes of the same study, in their order. The list may be empty. |
| `registration_sha256`, `planning_sha256` | The digests of the study's registration and of its planning record. The results have to state the same two. |
| `scorer_sha256` | The digest of the scorer that will decide, as `study scorer` prints it. |
| `rule` | The rule of the decision, in the same form as in the [cohort document](improvement.md#the-cohort-document). |
| `epochs` | At most 1000 planned epochs in their order, each with an `epoch_id` and the names of at most 1000 blocks in `block_ids`. A plan has at most 20 000 blocks. |
| `exclusions` | Up to 64 reasons for which a block may be left out, each a `reason` of one word with the `state` that a block left out for it has. |

The state of a reason is `missing` when the block was not observed, `abstained` when it was observed and the model gave no forecast, and `excluded` when it was observed and the plan leaves it out, for example because it only warms something up. Results that leave a block out for a reason that is not in the plan are refused.

A plan that cannot succeed is refused before the study runs: at least `minimum_epochs` of its epochs need `minimum_eligible_blocks` planned blocks.

## The scorer

A plan names the scorer by one digest, and a study with another scorer than the installed one is refused with the code `another_scorer`. The digest is the SHA-256 of the canonical JSON object that gives every Python source file of this package by its path and the SHA-256 of its bytes. It covers the whole package, so nobody has to judge which file has a part in a result.

`scorer FILE` writes this object into a new file, whose digest is therefore the one that the plan names. Keep it with the plan: whoever judges the results later can read what the digest covers, and the ten gates of [Probantia Admission](https://anulum.github.io/probantia-admission/latest/api/gates/) want it as a file. A file that is there is never replaced.

The price is that a plan belongs to one release. After an upgrade the old release has to be installed to ask an old study again.

A discovery loop cannot ask a study whose plan names another scorer, and reports it as faulty. `study declare` with that plan gives the reason.

## The results

The results are a folder with the file `cohort.json`, the [cohort document](improvement.md#the-cohort-document) that the score reads. Where somebody has already scored it, the folder also has `score.json`, the output of `probantia-experiments improvement score`. It has no other file.

The cohort lists the planned epochs in their order, and every planned block of a listed epoch stands there with its values or with its reason. An epoch that gave nothing lists all its blocks with the reason. Only a cohort that states `enrolment_complete: false` may leave whole epochs out; its outcome is `incomplete_enrolment`.

Results that depart from the plan are refused. The first ground of this list that applies is the one that is named:

| Ground | Applies when |
| --- | --- |
| `cohort_missing` | The folder has no `cohort.json`. |
| `unknown_file` | The folder has a file that is neither of the two. |
| `cohort_refused` | The cohort document breaks its own form. |
| `another_registration` | The cohort names another registration or another planning record. |
| `another_rule` | The rule is not the one of the plan, in any member or in the way a number is written. |
| `unplanned_unit` | An epoch or a block is listed that the plan does not know. |
| `unaccounted_unit` | A planned block of a listed epoch is missing without a word. |
| `another_order` | The epochs or the blocks of an epoch stand in another order than in the plan. |
| `misstated_enrolment` | `enrolment_complete` does not say whether every planned epoch is listed. |
| `unknown_exclusion` | A block was left out for a reason that the plan does not have. |
| `another_score` | `score.json` is not the score of the cohort. |

Nothing is said about the blocks or the outcome of refused results.

## What became of every block

For results that hold, the study names every planned block as `epoch/block` with its state:

| State | Reason that stands with it | When |
| --- | --- | --- |
| `scored` | none | The block has a part in the score. |
| `missing`, `abstained`, `excluded` | the word from the cohort | The block was left out for a reason of the plan, which gives the state. |
| `excluded` | the epoch has fewer eligible blocks than the rule needs | The block has values, but its epoch does not count. |
| `missing` | the cohort does not list the epoch | The cohort says that it is not complete. |

The outcome is one of the [six outcomes](improvement.md#the-outcome) of the score. With it stands the number of scored blocks whose mean over the arms is exactly zero for every alternative: blocks on which the model improved on nothing and was worse than nothing. The results are accepted whatever their outcome is; `ask` exits with 0 for each of the six.

## Comparing two results

Two results of one plan, for example the original and a repetition, agree when

- every planned block has the same state for the same reason,
- the outcome and every condition of the rule are the same, and
- every bound and width has the same relation to its threshold.

Everything else that differs is reported with both values and decides nothing: the means, spreads, bounds and widths, and the secondary estimates. When either of the two results is refused, the answer is `undecided` and names the ground.

## Offering a study to others

A package that holds a frozen plan offers its study by an entry point of the group `probantia.experiments`. The entry point names a function without arguments that returns the study:

```toml
[project.entry-points."probantia.experiments"]
"recall-forecast" = "recall_forecast:study"
```

```python
from importlib import resources

from probantia_experiments.study import ImprovementStudy


def study() -> ImprovementStudy:
    """Return the study with the plan that this package holds."""
    plan = resources.files("recall_forecast") / "plan.json"
    return ImprovementStudy(plan.read_bytes())
```

This package holds no plan and offers no study of its own.

## Exit codes

| Exit code | Meaning |
| --- | --- |
| 0 | The digest is stated, the plan holds, the results hold against it, or the two results agree. |
| 2 | The plan is refused, or the results are no folder of regular files. The codes are those of the [improvement reference](improvement.md#refusals) and `another_scorer`. |
| 3 | A file or folder cannot be read, or the report cannot be written. |
| 4 | The command was called with arguments that its usage does not know. |
| 5 | The results are refused, or two results differ or cannot be compared. |

## What a study does not show

- **That the plan came first.** The study compares two documents and knows no time. That the plan is older than the values has to be shown where the freeze was recorded. A plan that was written after the results holds against them perfectly.
- **That the installed files are the ones that ran.** The digest covers the source files as they lie in the installation. It does not show that Python ran them unchanged, and it covers neither the interpreter nor other packages.
- **That a reason is true.** A block that is said to have failed may have had an unwelcome value. The plan bounds the words, not the honesty of whoever uses them. Compare the numbers of missing and abstained blocks with what was expected.
- **That the values are right.** Everything that [a score does not show](improvement.md#what-a-score-does-not-show) about the measurements, their pairing and the independence of the epochs is not shown by a study either.
- **That a repetition is independent.** Two results that agree may be two copies of one. `compare` reads what the folders hold and not where it came from.

::: probantia_experiments.study
