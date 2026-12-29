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

- the package `probantia-experiments`, with the experiment harness and a command that prints the declared design;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

One capability of Probantia Experiments is implemented as a prototype: the experiment harness. Adapters, inspectors, planted challenges and scorers do not exist yet, and the metadata keeps claims and qualified record formats empty.

## The experiment harness

`probantia_experiments.common` runs one step of an experiment at a time.

1. **Admission.** The digest of the frame and those of its documents are computed before anything is interpreted or started.
2. **Randomness.** The release of the secret is checked against the commitment that the frame holds.
3. **Isolation.** A launcher enters new namespaces, proves that a connection which worked before now fails, refuses itself sockets and only then becomes the step.
4. **End.** Every process of the step has ended when the report is returned.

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
