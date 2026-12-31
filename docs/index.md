<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — repository foundation
-->

# Probantia Experiments

Probantia Experiments holds an experiment to the plan that was frozen before it ran. Its executable surface is the package `probantia-experiments`, a prototype with the [experiment harness](api/harness.md) and with a command that [scores a paired improvement](api/improvement.md) over three alternatives, checks such a score, [holds results against a frozen plan](api/study.md), [seals and scores planted challenges](api/challenge.md), [compares a predicted validity boundary](api/boundary.md) with what happened and prints the declared state, and repository validation tooling. It has no inspect command, no adapter of a named experiment and no scorer that writes the benchmark format.

When finished, it will hold the Discovery side of each experiment: adapters behind a protocol, inspectors that never recompute domain decisions, a planted challenge for each check and forecast scorers.

No domain model or oracle lives here, and an oracle rule is never restated as a literal.

Probantia Experiments is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

Read the tutorials on [the declared state](tutorials/first-report.md), on [a first step](tutorials/first-step.md), on [a first score](tutorials/first-score.md), on [a first study](tutorials/first-study.md), on [a first challenge](tutorials/first-challenge.md) and on [a first boundary](tutorials/first-boundary.md), [Architecture](ARCHITECTURE.md), [validation tooling](validation-tooling.md), [data boundaries](THREAT_MODEL.md) and the [repository boundary decision](adr/0001-repository-boundary.md).
