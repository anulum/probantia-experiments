<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — repository foundation
-->

<p align="center">
  <img src="docs/assets/probantia_experiments_header.png" width="1280" alt="Probantia Experiments — experiment adapters, inspectors and scorers">
</p>

# Probantia Experiments

[![Repository correctness](https://github.com/anulum/probantia-experiments/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/anulum/probantia-experiments/actions/workflows/ci.yml)
[![Documentation](https://github.com/anulum/probantia-experiments/actions/workflows/docs.yml/badge.svg?branch=main)](https://github.com/anulum/probantia-experiments/actions/workflows/docs.yml)
[![Coverage](https://codecov.io/gh/anulum/probantia-experiments/graph/badge.svg)](https://codecov.io/gh/anulum/probantia-experiments)
[![Sponsor](https://img.shields.io/badge/Sponsor-GitHub%20Sponsors-ea4aaa?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/anulum)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-anulum-ffdd00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/anulum)
[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-blue.svg)](LICENSE)
[![REUSE status](https://api.reuse.software/badge/github.com/anulum/probantia-experiments)](https://api.reuse.software/info/github.com/anulum/probantia-experiments)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17491/badge)](https://www.bestpractices.dev/projects/17491)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/anulum/probantia-experiments/badge)](https://scorecard.dev/viewer/?uri=github.com/anulum/probantia-experiments)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24905898.svg)](https://doi.org/10.5281/zenodo.24905898)

Probantia Experiments holds an experiment to the plan that was frozen before it ran. Today it has five parts. The harness runs the steps of an experiment under one frozen frame. The first scorer decides whether one model improves on three alternatives, with whole epochs as the unit of inference, and states every number that the decision rests on. The study holds the results behind such a score against the plan and accounts for every planned block. The planted challenge finds out by hidden defects whether a check notices them. The boundary study asks whether a model that replaces a simulator knows where it holds.

When finished, Probantia Experiments will hold the Discovery side of each experiment: the adapters through which the discovery cycle inspects an experiment's inputs and outputs, without ever owning the domain model or its oracle. It will cover:

- one adapter per experiment, implementing the adapter protocol from Probantia Admission;
- inspectors that check retained files, arrays and reported facts without recomputing domain decisions;
- planted challenges that test whether a check can be fooled;
- further forecast scorers, and the projection of their scores into the benchmark format.

Probantia Experiments is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

**What this checkout holds:** the package `probantia-experiments`, a prototype of the harness that every experiment will run in and of a first scorer, with a command that scores a paired improvement over three alternatives, checks such a score, holds results against a frozen plan, seals and scores planted challenges, compares a predicted validity boundary with what happened and prints the declared state of the project, and the repository's validation tooling and documentation. Full foundation qualification is in progress.

There is no inspect command, no adapter of a named experiment, no planted challenge of one and no scorer that writes the benchmark format.

**What does not exist yet:**

- the adapter of a named experiment, or an inspector;
- a planted challenge set;
- a record of an enrolment; a cohort and a plan can only name one by its digest;
- a scorer that writes the benchmark format.

## Run a step under a frozen frame

An experiment is planned before it runs. The harness holds it to that plan:

- **One frame.** A step runs only under the frame whose digest the experiment recorded, and only while every document of the plan has the bytes that the frame lists.
- **No undeclared network.** A step runs in namespaces of its own and cannot make a socket, unless the frame declares a network. Where the isolation cannot be established and proved, nothing runs.
- **No late randomness.** A custodian who is not the author commits to a secret before the frame is sealed and releases it once, for the final frame. Every random number is derived from it.

The harness needs Linux on x86-64 or 64-bit ARM. It does not separate the step from the file system. The [reference](docs/api/harness.md) says what is and what is not isolated, and the [tutorial](docs/tutorials/first-step.md) runs a first step.

## Score a paired improvement

A cohort document holds the frozen rule and, for every epoch, the blocks with their improvements over each of the three alternatives. One command scores it, and another one checks a score that somebody hands over by computing it again:

```text
probantia-experiments improvement score cohort.json > score.json
probantia-experiments improvement verify score.json cohort.json
```

The score has one of six outcomes, in a fixed order: `incomplete_enrolment`, `insufficient_support`, `practically_established`, `insufficient_precision`, `detected_below_margin` and `not_detected`. Beside the outcome it states every condition of the rule, the denominators, and each epoch and block that was left out. The numbers are the same on every platform.

The scorer reads values that were already averaged per arm. A confirmed score is the right computation from them; it does not prove that the paired measurements really were paired, or that the epochs are independent. The cohorts in the tests and on the pages are synthetic. The [reference](docs/api/improvement.md) defines every number and lists what a score does not show; the [tutorial](docs/tutorials/first-score.md) scores a small cohort step by step.

## Hold results against a frozen plan

Before a study runs, its plan states the rule, every planned block, every reason for which a block may be left out, and the scorer by its digest. Afterwards the results are held against it:

```text
probantia-experiments study declare plan.json
probantia-experiments study ask plan.json results
probantia-experiments study compare plan.json first second
```

`ask` refuses results that depart from the plan, on the first of a closed list of grounds, for example a block that is missing without a word or a rule that became easier. For results that hold it names the state of every planned block and the outcome of the score. `compare` says whether a repetition came to the same decisions.

The study answers through the adapter protocol of Probantia Admission, so a package that holds a frozen plan can offer its study to a discovery loop by an entry point. An accepted result follows the plan; it does not show that the plan is older than the values. The [reference](docs/api/study.md) lists every ground and every limit, and the [tutorial](docs/tutorials/first-study.md) goes through a small study.

## Planted challenge

Whether a check notices more than the defects of its own tests is found out with files that it has not seen, some of them with a planted defect. What is planted, and what the check has to show, is fixed before it answers:

```text
probantia-experiments challenge seal draft.json files sealed
probantia-experiments challenge check sealed/bundle
probantia-experiments challenge score sealed/bundle/set.json sealed/key.json answers.json
```

The bundle names every file by its digest and holds the digest of the key, which stays with the planter until the answers stand. Exact binomial tails decide for each class of defects, and for false alarms, whether the check held, failed or left the question open. No check of an experiment has been tested by one yet. See the [reference](docs/api/challenge.md) and the [tutorial](docs/tutorials/first-challenge.md).

## Predicted validity boundary

A learned model that replaces a simulator holds in some places and not in others. Its report says where, and that report can be tested: for every held-out point it is fixed beforehand whether the model will reproduce the simulator there.

```text
probantia-experiments boundary declare plan.json
probantia-experiments boundary ask plan.json results
probantia-experiments boundary score plan.json results
```

A point passes when the model has the same events at the same steps and stays within the limit of every channel. All of it is decided without rounding, so a value on the limit has one answer on every machine. The score names every file on which it rests by its digest. The boundary is supported only when every point was tested and had the predicted result; one wrong prediction is enough against it. No model of an experiment has been studied yet. See the [reference](docs/api/boundary.md) and the [tutorial](docs/tutorials/first-boundary.md).

## Boundary

**What this project owns.** The records of the first five rows exist; the other three are planned.

| Record | Scope |
|---|---|
| Improvement cohort | The frozen rule of a paired comparison and its epochs, blocks and values |
| Improvement plan | What is frozen before a study: the rule, the scorer, the planned blocks and the reasons for leaving one out |
| Improvement score | The outcome of a cohort with its bounds, conditions, denominators and secondary estimates |
| Planted challenge | The draft, the sealed set, its key, the answers of a check and their score |
| Predicted boundary | The plan with every prediction, what became of every reference and rollout, and the score |
| Adapter declaration | Which experiment an adapter serves, the protocol version and the pinned domain distribution it reads |
| Inspection report | What an inspector checked, against which bound parameters, and every refusal |
| Scorer projection | A forecast score projected into the benchmark format, with its numeric environment |

**Static imports allowed by the design:** only Probantia Admission, whose adapter protocol the study answers, and Congruentia Benchmark, which nothing imports yet. A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

**Records read without importing their code:**

| Source | Records consumed |
|---|---|
| Domain projects | released, pinned distributions and digest-pinned domain-side invocations |
| Oracle editions | their published parameters by digest; an oracle rule is never restated as a literal |

**Planned downstream:** Probantia loads its adapters through an entry point and never imports them.

**Explicit non-claims and operating boundaries:**

- No domain model, simulator or oracle lives here; oracle values stay with their domain.
- An inspector checks; it never recomputes a domain decision.
- Domain code is consumed only as a released, pinned distribution, never an editable sibling checkout.

## Current tooling

Repository controls inspect:

- metadata and source attribution;
- workflows and dependency alignment;
- native documentation and repository inventory;
- preflight orchestration.

Metadata declares computational-prototype maturity with five implemented capabilities, the experiment harness, the improvement score, the improvement study, the planted challenge and the validity boundary, and an empty claim inventory.

- Use the exact environment in [Contributing](CONTRIBUTING.md).
- Full CI and preflight belong in CI or in an explicitly admitted pre-push environment.
- See [Validation](VALIDATION.md) for the maintained validation scope.

## Intended evidence

Every score names the environment that computed it, and its numbers do not depend on that environment, so a replay on another platform gives the same score. When finished, every inspection will bind the oracle edition's parameters by digest.

The schemas of the improvement cohort, its plan and its score, of the five documents of a planted challenge, and of the plan, the attempts and the score of a boundary study are implemented as prototypes. None of the three planned ones is registered or qualified here.

## Documentation and support

The [documentation](https://anulum.github.io/probantia-experiments/) has six tutorials, the command reference and the validation tooling. Read also [Architecture](ARCHITECTURE.md), [support](SUPPORT.md), [security reporting](SECURITY.md) and [citation metadata](CITATION.cff). Each release is archived on Zenodo. The DOI badge links the concept DOI, which always resolves to the newest archived release.

**Not claimed:**

- a hosted service or a package on PyPI;
- an inspected experiment, a challenge result or the result of any experiment.

## Licence

Source is licensed under [AGPL-3.0-or-later](LICENSE). A commercial licence is available through the contact in [NOTICE](NOTICE.md).

<p align="center">
  <a href="https://www.anulum.li">
    <img src="docs/assets/protoscience_logo.png" height="44" alt="PROTOSCIENCE">
  </a>
  <br><br>
  <a href="https://www.anulum.li">
    <img src="docs/assets/brand/anulum_aaa_transparent.png" height="70" alt="ANULUM">
  </a>
  &nbsp;&nbsp;&nbsp;&nbsp;
  <a href="https://www.anulum.li">
    <img src="docs/assets/fortis_studio_logo.jpg" height="70" alt="Fortis Studio">
  </a>
  <br>
  <em>Developed by <a href="https://www.anulum.li">ANULUM</a> / Fortis Studio under PROTOSCIENCE</em>
</p>

## Text and data mining reservation

The rightsholder, Miroslav Šotek (ANULUM), expressly reserves the use of the
works in this repository for text and data mining, including the collection of
this content for, and its use in, training, fine-tuning or evaluating machine
learning and artificial intelligence models, in accordance with Article 4(3) of
Directive (EU) 2019/790 and the national provisions transposing it.

No permission for such use has been granted beyond what the licence in
`LICENSE` grants. This reservation does not change that licence: uses the
licence permits remain permitted on its terms, including its attribution and
share-alike conditions.

Reservation made on 2026-12-03. Requests for permission: contact the
rightsholder through the contact listed in this repository.
