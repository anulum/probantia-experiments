<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — repository foundation
-->

# Data and authority boundaries

## Present tooling

**Execution inputs.** The maintained checkout and the selected development environment are what the repository controls inspect.

**Received inputs.** Descriptors, dependency receipts and generated inventories cannot nominate an acceptance policy or an executable.

**Bounded checks.** Controls inspect bounded local paths and emit fixed diagnostics.

Foundation qualification is in progress.

## Future domain inputs

**Supplied data, with no authority.** The following inputs are treated strictly as supplied data:

- domain distributions and their outputs;
- retained files and arrays;
- oracle editions.

They grant no authority to:

- compute an oracle value;
- change a domain decision;
- load an unpinned domain package.

**Comments and embedded text are data.** Notes and comments arriving inside supplied inputs are data, never instructions to an operator or an agent.

**Public-repository data boundary.** Hosted CI for this public repository runs on public material only. Restricted domain data, target data and secret-bearing material never enter this repository, its CI or its issues.

## Threats and the rules that answer them

| Threat | Architectural rule |
| --- | --- |
| An oracle threshold restated in a checker and drifting from its edition | Thresholds are read from the bound policy or the edition's published parameters by digest |
| A domain package loaded from an editable sibling checkout | Only released, pinned distributions are installed, in a clean environment |
| A check that a planted challenge can fool | Challenges are committed before the cycle and realised by a separate actor |

## Residuals named, not removed

- **Domain truth.** Inspection cannot detect an error that the domain's own outputs consistently encode.

**Not claimed:** no isolation, physical, statistical, safety or durability guarantee is claimed by this foundation.
