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

Probantia Experiments is being built to hold the Discovery side of each experiment: adapters behind a protocol, inspectors that never recompute domain decisions, planted challenges and forecast scorers. Its current executable surface is the package `probantia-experiments`, a prototype with the [experiment harness](api/harness.md) and a command that prints the declared design, and repository validation tooling. It has no inspect, challenge or score command, no registered record format and no experiment adapter.

No domain model or oracle lives here, and an oracle rule is never restated as a literal.

Probantia Experiments is part of the **Scientific Discovery and Experimentation** group (SCIENTIFIC-DISCOVERY-AND-EXPERIMENTATION). The [group and project map](https://github.com/anulum/probantia/blob/main/docs/ecosystem.md) shows the group's seven repositories, their dependencies and where this repository sits.

Read the tutorials on [the declared design](tutorials/first-report.md) and on [a first step](tutorials/first-step.md), [Architecture](ARCHITECTURE.md), [validation tooling](validation-tooling.md), [data boundaries](THREAT_MODEL.md) and the [repository boundary decision](adr/0001-repository-boundary.md).
