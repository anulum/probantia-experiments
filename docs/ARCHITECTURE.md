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

## Intended domain boundaries

| Record | Responsibility | Required evidence |
| --- | --- | --- |
| Adapter declaration | One experiment's adapter | Protocol version and pinned distribution digest |
| Inspection report | What was checked | Bound parameter digests and every refusal |
| Planted challenge set | Can a check be fooled | Commitment before the cycle and a separate realising actor |
| Scorer projection | A score in the benchmark format | Numeric environment and projection digest |

## Isolation

- **Released domain code only.** Domain packages are installed from pinned releases in a clean environment.
- **One-way imports.** Adapters import Probantia Admission and Congruentia Benchmark only.
- **Dependencies.** A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

## Planned record schemas

- `probantia_experiments.adapter_declaration.v1`
- `probantia_experiments.inspection_report.v1`
- `probantia_experiments.planted_challenge_set.v1`
- `probantia_experiments.scorer_projection.v1`

These are planned identifiers. None of them is registered or qualified here.

Read [validation tooling](validation-tooling.md) for the executable repository interfaces.
