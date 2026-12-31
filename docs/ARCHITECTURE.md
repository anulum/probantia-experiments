<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — repository foundation
-->

# Repository architecture

## Current executable tooling

**What it contains:** the repository's metadata, source-provenance, workflow, dependency-alignment, documentation, inventory and preflight controls.

**What each control does:** it inspects its fixed, declared local scope.

**What received metadata cannot do:** select another acceptance policy or grant domain authority.

Foundation qualification is in progress.

## Implemented capabilities

The package has five capabilities, the [experiment harness](api/harness.md), the [improvement score](api/improvement.md), the [improvement study](api/study.md), the [planted challenge](api/challenge.md) and the [boundary study](api/boundary.md). The improvement study rests on the score. Otherwise none of the five imports another.

### The harness

| Module | Responsibility |
| --- | --- |
| `probantia_experiments.common.launch` | Starts one step for a launcher that keeps the record of a run |
| `probantia_experiments.common.harness` | Runs one step and reports how it ended |
| `probantia_experiments.common.custody` | Keeps a secret and releases it once |
| `probantia_experiments.common.randomness` | Derives random numbers from a released secret |
| `probantia_experiments.common.frame` | Admits the sealed frame and its documents |
| `probantia_experiments.common.refusal` | The refusal with a closed code |

The step and the custody do not import each other; both read the frame through the modules below them. `make discipline` refuses an import against this direction. The program that isolates a step imports the standard library only. A launcher finds the harness by an entry point; neither side imports the other.

### The score

| Module | Responsibility |
| --- | --- |
| `probantia_experiments.command` | One entry point that hands the arguments to a group |
| `probantia_experiments.improvement` | The score, its comparison with a recorded one and their command |
| `probantia_experiments.refusal` | The refusal of a document with a closed code |

Below them lie modules without a public interface: the secondary estimates above the primary result, the reader of the cohort document and the quantiles of Student's t below it, and strict JSON at the bottom. `make discipline` refuses an import against this direction.

### The study

| Module | Responsibility |
| --- | --- |
| `probantia_experiments.study` | Holds results against a frozen plan and answers the adapter protocol |

The reader of the plan lies below it and shares the form of the rule with the reader of the cohort. The study computes no number of its own: the outcome, the bounds and the estimates are those of the score. It imports `probantia_admission.adapter` for the words of the protocol. Probantia finds a study by an entry point of the group `probantia.experiments`; this package declares none, because it holds no plan.

### The challenge

| Module | Responsibility |
| --- | --- |
| `probantia_experiments.challenge` | Seals a challenge, holds a bundle against its set and scores the answers of a check |

Below it lie the readers of its documents and the exact binomial tails. It writes new files with the function that also keeps the secret of the harness.

### The boundary study

| Module | Responsibility |
| --- | --- |
| `probantia_experiments.boundary` | Compares a predicted validity boundary with trajectories and answers the adapter protocol |

Below it lie the score of the points, the reader of the results, the arithmetic of trajectories and the reader of the plan, each above the next. It shares with the improvement study the digest of the installed scorer and the commands that every study has.

## Intended domain boundaries

| Record | Responsibility | Required evidence |
| --- | --- | --- |
| Adapter declaration | One experiment's adapter | Protocol version and pinned distribution digest |
| Inspection report | What was checked | Bound parameter digests and every refusal |
| Planted challenge | Does the check of an experiment notice defects | A set sealed before the cycle, a separate realising actor and the proven order of set, answers and key |
| Scorer projection | A score in the benchmark format | Numeric environment and projection digest |

## Isolation

- **Released domain code only.** Domain packages are installed from pinned releases in a clean environment.
- **One-way imports.** Adapters import Probantia Admission and Congruentia Benchmark only. The study imports the first; nothing imports the second yet.
- **Dependencies.** A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

## Record schemas

Implemented as prototypes, each hosted in `schemas/` and shipped with the package:

- `probantia_experiments.boundary_attempts.v1`
- `probantia_experiments.boundary_plan.v1`
- `probantia_experiments.boundary_score.v1`
- `probantia_experiments.improvement_cohort.v1`
- `probantia_experiments.improvement_plan.v1`
- `probantia_experiments.improvement_score.v1`
- `probantia_experiments.planted_challenge_answers.v1`
- `probantia_experiments.planted_challenge_draft.v1`
- `probantia_experiments.planted_challenge_key.v1`
- `probantia_experiments.planted_challenge_score.v1`
- `probantia_experiments.planted_challenge_set.v1`

Planned:

- `probantia_experiments.adapter_declaration.v1`
- `probantia_experiments.inspection_report.v1`
- `probantia_experiments.scorer_projection.v1`

The planned identifiers are declarations. None of these three is registered or qualified here.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
