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

- the package `probantia-experiments`, with the experiment harness and a command that scores a paired improvement, checks such a score and prints the declared state;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

Two capabilities of Probantia Experiments are implemented as prototypes: the experiment harness, and the improvement score with its two record formats. Adapters, inspectors and planted challenges do not exist yet, and the metadata keeps the claims empty.

## The experiment harness

`probantia_experiments.common` runs one step of an experiment at a time.

1. **Admission.** The digest of the frame and those of its documents are computed before anything is interpreted or started.
2. **Randomness.** The release of the secret is checked against the commitment that the frame holds.
3. **Isolation.** A launcher enters new namespaces, proves that a connection which worked before now fails, refuses itself sockets and only then becomes the step.
4. **End.** Every process of the step has ended when the report is returned.

## The improvement score

`probantia_experiments.improvement` is a pure function over one document, with a command around it.

1. **Reading.** The document is strict JSON in a closed form. Decimal text becomes an exact number.
2. **Primary result.** Arms, blocks and epochs are averaged in this order. The epochs give a one-sided bound and an interval width for each of the three alternatives, and the frozen rule gives the outcome.
3. **Secondary estimates.** Three other estimates name the primary result by its digests. They are computed after it and cannot change it.
4. **Verification.** A score is checked by computing it again; every place that differs is reported with a closed code.

The registration and the enrolment stand in the document as digests. A record of the enrolment will be a separate part, and a cohort that it writes needs no change of this function.

## Intended data flow

When finished, the parts will work together in this order:

1. **Declaration.** An adapter declares its experiment and the pinned domain distribution it reads.
2. **Inspection.** Inspectors check retained files and reported facts against bound parameters.
3. **Challenges.** Planted challenges, committed beforehand, test whether the checks can be fooled.
4. **Scoring.** Forecast scores are projected into the benchmark format.

## Ownership

**This project owns** the implemented and the planned Probantia Experiments records and their boundary rules.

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
