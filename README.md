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

Probantia Experiments is being built to hold the Discovery side of each experiment: the adapters through which the discovery cycle inspects an experiment's inputs and outputs, without ever owning the domain model or its oracle. It covers:

- one adapter per experiment, implementing the adapter protocol from Probantia Admission;
- inspectors that check retained files, arrays and reported facts without recomputing domain decisions;
- planted challenges that test whether a check can be fooled;
- forecast scorers that project outcomes into the benchmark format.

Probantia Experiments is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

**What this checkout holds:** the package `probantia-experiments`, a prototype of the harness that every experiment will run in, with a command that prints the declared design, the repository's validation tooling and documentation. Full foundation qualification is in progress.

There is no inspect, challenge or score command, no registered record format, and no experiment adapter, planted challenge or score.

**What does not exist yet:**

- an experiment adapter or inspector;
- a planted challenge set;
- a forecast scorer;
- a registered record schema.

## Run a step under a frozen frame

An experiment is planned before it runs. The harness holds it to that plan:

- **One frame.** A step runs only under the frame whose digest the experiment recorded, and only while every document of the plan has the bytes that the frame lists.
- **No undeclared network.** A step runs in namespaces of its own and cannot make a socket, unless the frame declares a network. Where the isolation cannot be established and proved, nothing runs.
- **No late randomness.** A custodian who is not the author commits to a secret before the frame is sealed and releases it once, for the final frame. Every random number is derived from it.

The harness needs Linux on x86-64 or 64-bit ARM. It does not separate the step from the file system. The [reference](docs/api/harness.md) says what is and what is not isolated, and the [tutorial](docs/tutorials/first-step.md) runs a first step.

## Boundary

**What this project owns:**

| Record | Scope |
|---|---|
| Adapter declaration | Which experiment an adapter serves, the protocol version and the pinned domain distribution it reads |
| Inspection report | What an inspector checked, against which bound parameters, and every refusal |
| Planted challenge set | Challenges committed before a cycle, realised only by a separate actor |
| Scorer projection | A forecast score projected into the benchmark format, with its numeric environment |

**Static imports allowed by the design, none of them made yet:** only Probantia Admission and Congruentia Benchmark. A dependency between the group's repositories is a pinned local release (a wheel and its digest), never a sibling path or an editable install, and it points one way only.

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

Metadata declares computational-prototype maturity with one implemented capability, the experiment harness, and an empty claim inventory.

- Use the exact environment in [Contributing](CONTRIBUTING.md).
- Full CI and preflight belong in CI or in an explicitly admitted pre-push environment.
- See [Validation](VALIDATION.md) for the maintained validation scope.

## Intended evidence

Every inspection will bind the oracle edition's parameters by digest, and every score will carry its numeric environment so that a replay on another platform can reproduce it.

None of the planned record schemas is registered or qualified by this foundation.

## Documentation and support

The [documentation](https://anulum.github.io/probantia-experiments/) has a tutorial, the command reference and the validation tooling. Read also [Architecture](ARCHITECTURE.md), [support](SUPPORT.md), [security reporting](SECURITY.md) and [citation metadata](CITATION.cff). Each release is archived on Zenodo. The DOI badge links the concept DOI, which always resolves to the newest archived release.

**Not claimed:**

- a hosted service or a package on PyPI;
- an inspected experiment, a challenge result or a score.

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
