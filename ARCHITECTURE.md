<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — repository foundation
-->

# Architecture

## Current executable surface

The checkout contains:

- the package `probantia-experiments`, whose command prints the declared design;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

No domain component of Probantia Experiments is implemented yet. The metadata keeps domain capabilities, claims and qualified record formats empty.

## Intended data flow

1. **Declaration.** An adapter declares its experiment and the pinned domain distribution it reads.
2. **Inspection.** Inspectors check retained files and reported facts against bound parameters.
3. **Challenges.** Planted challenges, committed beforehand, test whether the checks can be fooled.
4. **Scoring.** Forecast scores are projected into the benchmark format.

## Ownership

**This project owns** the planned Probantia Experiments records and their boundary rules.

**Owned elsewhere:**

| Responsibility | Owner |
|---|---|
| the adapter protocol and admission | Probantia Admission |
| the benchmark format | Congruentia Benchmark |
| the cycle that calls adapters | Probantia |
| domain models, simulators and oracles | the domain projects |

## Interpretation

- **Checks, not science.** An adapter shows that evidence is intact and complete, not that a domain model is right.
- **No restated rules.** A threshold that belongs to an oracle is read from its published edition, never written here.

Read [the documentation architecture](docs/ARCHITECTURE.md) for the planned records, domain rules and schema identifiers.
