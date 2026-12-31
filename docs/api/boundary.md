<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — boundary reference
-->

# Predicted validity boundary

A learned model that replaces a simulator holds in some places and not in others. An honest one comes with a report that says where. This study asks whether the report was right: for every held-out point it was fixed beforehand whether the model will reproduce the simulator there, and the study compares.

```text
probantia-experiments boundary scorer [FILE]
probantia-experiments boundary declare PLAN
probantia-experiments boundary ask PLAN FOLDER
probantia-experiments boundary score PLAN FOLDER
probantia-experiments boundary compare PLAN FIRST SECOND
```

`scorer` prints the digest of the installed scorer, which a plan has to name, and writes the [document with this digest](study.md#the-scorer) into a file when one is given. `declare` checks a plan and prints what the study says about itself. `ask` says whether results hold against the plan, what became of every point and whether the boundary is supported. `score` prints everything behind that answer. `compare` says whether a replay agrees with the first results. The [tutorial](../tutorials/first-boundary.md) goes through all five.

The package knows nothing of the model or of the simulator. Both give trajectories, and a trajectory has events. `declare`, `ask` and `compare` answer in the words of the adapter protocol of Probantia Admission, like the [improvement study](study.md).

## The plan

The plan is strict JSON of at most 16 MiB in the closed form of the schema `probantia_experiments.boundary_plan.v1`. It is written and frozen before the model is trained.

| Member | Content |
| --- | --- |
| `schema_id` | `probantia_experiments.boundary_plan.v1`. |
| `name` | The name of the study: at most 64 letters, digits, points, underscores and hyphens, the first a letter or a digit. |
| `earlier_freeze_sha256s` | The digests of up to 64 earlier freezes of the same study, in their order. |
| `scorer_sha256` | The digest of the scorer that will decide, as `boundary scorer` prints it. It covers the whole package, as for a [study](study.md#the-scorer). |
| `steps` | The number of steps of a complete trajectory, at most 100 000. |
| `channels` | Up to 16 numbers that every step has, each with a `name`, the `limit` of its root mean square error and `replay_atol`, the absolute part of the tolerance between two replays. |
| `event` | The `channel` that an event resets, its `reset` value, the `peak` below which it stays after every other step, and in `greatest_shift` how many steps an event may come earlier or later than in the reference. |
| `replay_rtol` | The relative part of the tolerance between two replays. |
| `points` | Up to 10 000 held-out points, each with a `name`, its `region`, `inside` or `outside`, and the `prediction` of the report, `pass` or `fail`. Both regions need a point. |
| `required_inside_passes` | How many points inside have to pass before the outside means anything. |

Decimal numbers are text and are taken exactly. `reset` and `peak` are compared with the numbers of a trajectory, so the nearest binary64 number stands for each.

## The results

The results are a folder.

| File | Holds |
| --- | --- |
| `attempts.json` | The digest of the model in `model_sha256`, that of its report in `report_sha256`, and for every point in the order of the plan the `state` and the `sha256` of its `reference` and of its `rollout`. The form is the schema `probantia_experiments.boundary_attempts.v1`. |
| `reference/NAME` | What the simulator gives at the point. |
| `rollout/NAME` | What the model gives there when it only ever sees its own earlier state. |

A trajectory file has one packet for each step: every channel in the order of the plan as an IEEE 754 binary64 number, then the event as one byte, 0 or 1. All of it is little-endian, without a header and without padding. The initial state is not in the file.

| State | Means |
| --- | --- |
| `complete` | The file has every step, and every packet keeps the rules. |
| `failed` | The last packet breaks a rule: a number is not finite, an event does not have the reset value, or another step is not below the peak. Nothing comes after it. Only a rollout can fail. |
| `incomplete` | The file ends early, and no packet breaks a rule. Nobody has seen the model fail. Only a rollout can be incomplete. |
| `not_acquired` | There is no file, and `sha256` is null. |

Results that do not hold together are refused. The first ground of this list that applies is the one that is named:

| Ground | Found when |
| --- | --- |
| `attempts_missing` | The folder has no `attempts.json`. |
| `attempts_refused` | The document is not strict JSON or departs from its form. |
| `other_points` | The points are not those of the plan in their order. |
| `other_files` | A file is missing or is one too many. |
| `other_bytes` | A file does not have its digest. |
| `broken_file` | A file has no whole packets, more steps than the plan, or an event that is neither 0 nor 1. |
| `broken_reference` | A reference is not complete, or breaks a rule. |
| `misstated_rollout` | A rollout says something else than its state. |

## When a point passes

A rollout reproduces the simulator at a point when all of these hold:

- it has as many events as the reference, and each comes at most `greatest_shift` steps earlier or later than its counterpart, paired in their order;
- for every channel the root mean square error over all steps is at most the limit.

Nothing is cut off and nothing is warped. A binary64 number is a fraction, so the mean of the squares is computed without rounding and compared with the square of the limit. A value on the limit passes, on every machine.

A failed attempt is an observed failure. An incomplete one, and a point without a reference or a rollout, has no result.

## The three answers

| Answer | `supported` | `not_supported` | `undecided` |
| --- | --- | --- | --- |
| `boundary` | Every point has a result, each is the predicted one, and enough points inside pass. | A point has another result than the predicted one, whatever is missing. | Otherwise. |
| `inside` | Every point inside passes. | One fails. | Otherwise. |
| `outside` | Every point outside fails. | One passes. | Otherwise. |

`outside` is `not_evaluable` when fewer points inside pass than the plan requires. A model that fails everywhere has no boundary, although every prediction of a failure would come true.

`boundary` is the outcome of the study in the words of the adapter protocol; the points whose result is not the predicted one score zero.

## The score

`score` prints one document in the form of the schema `probantia_experiments.boundary_score.v1`. It names everything on which it rests, so another party can compute it again.

| Member | Content |
| --- | --- |
| `schema_id`, `status` | `probantia_experiments.boundary_score.v1` and `scored`. |
| `plan_sha256`, `scorer_sha256` | The digest of the plan as it was read, and that of the scorer. |
| `model_sha256`, `report_sha256` | The digests that `attempts.json` states. |
| `boundary`, `inside`, `outside` | The three answers. |
| `table` | How many points passed, failed or are unavailable, by region and prediction. |
| `points` | Every point in the order of the plan. |

Each point has its `name`, `region`, `prediction` and `result`, what is `missing` when there is none, and in `failed` the conditions that the model did not meet. `reference` and `rollout` have the state and the digest of both files. `errors` has the root mean square error and the greatest error of each channel, and `greatest_shift` the greatest distance of two paired events in steps. The errors are rounded to binary64 for the document only.

The answers are about one model file and these points. Points that follow from one training run and one rule are no sample, so nothing here speaks of significance.

## A replay

Two results agree when model and report are the same, every attempt has the same state, length and events, every point has the same result, and every number lies within the tolerance: the distance of two numbers is at most `replay_atol` of the channel plus `replay_rtol` times the greater amount of the two. The root mean square errors of a point may differ by `replay_atol` alone. Numbers that differ within the tolerance are counted in `reported` and decide nothing.

## The codes

| Exit code | Status | Meaning |
| --- | --- | --- |
| 0 | `stated`, `declared`, `accepted`, `scored`, `agrees` | The answer stands in the report. |
| 2 | `refused` with a `code` | The plan has a fault, or the folder has something else than regular files. |
| 3 | `unavailable` | A file or a folder cannot be read. |
| 4 | `invalid_invocation` | The arguments are not those of the usage. |
| 5 | `refused` with a ground, `differs`, `undecided` | The results do not hold, or the replay does not agree. |

## What is not shown

- That the plan is older than the model, and the model older than the references. The order is proved by whoever keeps the freezes.
- That the rollouts come from the model with the stated digest, that the model never saw a held-out point, or that the simulator is right.
- That the model holds between the points.

::: probantia_experiments.boundary
