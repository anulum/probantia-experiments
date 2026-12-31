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

- the package `probantia-experiments`, with the experiment harness and a command that scores a paired improvement, checks such a score, holds results against a frozen plan and prints the declared state;
- repository validation tooling;
- dedicated tests;
- workflow definitions;
- native documentation.

Five capabilities of Probantia Experiments are implemented as prototypes: the experiment harness, the improvement score with its two record formats, the improvement study with the format of its plan, the planted challenge with the formats of its five documents, and the boundary study with the formats of its plan, its attempts and its score. Adapters of named experiments and inspectors do not exist yet, and the metadata keeps the claims empty.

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

## The improvement study

`probantia_experiments.study` answers for results that a frozen plan foresaw.

1. **Plan.** It names the installed scorer by a digest, the whole rule, every planned block and every reason for which a block may be left out.
2. **Comparison with the plan.** Results that depart from it are refused on the first of a closed list of grounds, and nothing more is said about them.
3. **Account.** Every planned block has a state and, unless it was scored, a reason.
4. **Decision.** The outcome is that of the score. Two results are compared by the states of their blocks and by the decisions, not by the last digits.

The questions are those of the adapter protocol, so whoever asks needs to know nothing about blocks or scores.

## The planted challenge

`probantia_experiments.challenge` finds out by hidden defects whether a check notices them.

1. **Seal.** A draft names files, the recipe that made each and the class of its defect. The files are handed over under their digests; the key stays, and the set holds its digest and the rule.
2. **Answers.** Whoever runs the check states what it did with every file.
3. **Score.** A recipe is the unit, because its files depend on each other. For each class and for false alarms the exact binomial distribution decides: held, failed or undecided.

The module runs no check and shows no order in time. It uses the readers of files and of closed documents that the score uses, and nothing of the score or of the study.

## The boundary study

`probantia_experiments.boundary` asks whether a model knows where it holds.

1. **Plan.** It fixes the form of a trajectory, every limit, every held-out point and the result that is predicted for it, before the model is trained.
2. **Results.** Every file has its digest and says the same as its state. A model that failed has failed; a file that nobody made shows nothing.
3. **Points.** Events are paired in their order and counted in steps. Errors are fractions, compared without rounding.
4. **Three answers.** Whether all predictions came true, whether the model holds inside, and whether it fails outside, are kept apart.

The module knows neither the model nor the simulator, and it shows no order in time.

## Intended data flow

When finished, the parts will work together in this order:

1. **Declaration.** An adapter declares its experiment and the pinned domain distribution it reads.
2. **Inspection.** Inspectors check retained files and reported facts against bound parameters.
3. **Challenges.** Planted challenges of each experiment, sealed beforehand, show whether its checks notice defects.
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
