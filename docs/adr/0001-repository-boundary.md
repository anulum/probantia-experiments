<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — repository foundation
-->

# Decision: keep every experiment's Discovery-side code in Probantia Experiments, behind the adapter protocol

## Context

The first experiments were built with their checks entangled in the cycle machinery: generic mechanisms carried one experiment's content. Cutting the cycle out would either drag that content along or break it.

## Decision

**What Probantia Experiments owns:**

- adapter declaration;
- inspection report;
- planted challenge set;
- scorer projection.

**What it imports:** only Probantia Admission and Congruentia Benchmark.

**Owned elsewhere:**

| Responsibility | Owner |
|---|---|
| the adapter protocol and admission | Probantia Admission |
| the benchmark format | Congruentia Benchmark |
| the cycle that calls adapters | Probantia |
| domain models, simulators and oracles | the domain projects |

## Consequences

**What can be qualified now:** repository governance and validation tooling, before domain code exists.

**What it cannot qualify:** unimplemented schemas, checks or records.

**Architectural consequences:**

- The cycle stays generic; each experiment is one adapter.
- Untested inspectors get behavioural tests before they move here, never after.
- A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.
