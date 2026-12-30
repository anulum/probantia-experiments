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

## Steps of an experiment

The experiment harness starts programs that the experiment names.

- **What it holds back.** A program cannot run under another frame, reach a network that the frame does not declare, outlive its step or learn a variable of the harness that was not passed on.
- **What it does not hold back.** The program runs as the same user and can read and change every file of that user, the folder of a custodian included. The [reference](api/harness.md) lists every limit.
- **Who is trusted.** The people named in a frame are taken by their names. The custodian is trusted to keep the secret and the record of its release.

## Received documents

The improvement score and the study read documents that another party may have written.

- **Bounded reading.** A document is a regular file with one name and at most 16 MiB. A link, a pipe, a socket, a device and a file with a second name are refused. A cohort has at most 1000 epochs with at most 1000 blocks each and 64 arms, and the plan of a study at most 20 000 blocks.
- **Closed form.** A member that is missing, unknown or of another form is refused with a closed code. The detail names the place and never repeats the content.
- **No silent rounding.** Decimal numbers travel as text and are taken exactly. A binary fraction, `NaN` and an infinity are refused.
- **Nothing is written.** The command reads the named files and prints one report. It opens no connection and runs nothing that a document names.
- **What a document says about itself is not trusted.** A recorded score is confirmed only when it is computed again from its cohort. The digests of a registration and of a planning record are carried along; nothing here looks them up.
- **Results cannot change their plan.** A study takes the rule, the scorer, the blocks and the reasons for leaving one out from the plan alone and refuses results that state anything else. It cannot see when the plan was written, or whether a stated reason is true.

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

**Not claimed:** no physical, statistical, safety or durability guarantee is claimed by this foundation. The isolation of a step is what the reference of the harness states, and no more.
