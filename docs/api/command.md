<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — command reference
-->

# The probantia-experiments command

The package installs one command, named after the project, with five subcommand groups:

```text
probantia-experiments describe
probantia-experiments improvement score COHORT
probantia-experiments improvement verify SCORE COHORT
probantia-experiments study scorer [FILE]
probantia-experiments study declare PLAN
probantia-experiments study ask PLAN FOLDER
probantia-experiments study compare PLAN FIRST SECOND
probantia-experiments challenge seal DRAFT FILES NEW_FOLDER
probantia-experiments challenge check BUNDLE
probantia-experiments challenge score SET KEY ANSWERS
probantia-experiments boundary scorer [FILE]
probantia-experiments boundary declare PLAN
probantia-experiments boundary ask PLAN FOLDER
probantia-experiments boundary score PLAN FOLDER
probantia-experiments boundary compare PLAN FIRST SECOND
probantia-experiments --help
```

Everything after the group name goes unchanged to that group, which prints one JSON report, or its usage for `--help`, and chooses the exit code: 0 when done, 2 when a document is refused, 3 when a file is unavailable or the report cannot be written, 4 for an invalid invocation, also when its report cannot be written, and 5 for a score that is not the score of its cohort, for results that depart from their plan and for two results that do not agree. A missing or unknown group is an invalid invocation. See the [describe reference](describe.md), the [improvement reference](improvement.md), the [study reference](study.md), the [challenge reference](challenge.md) and the [boundary reference](boundary.md) for the five groups.

::: probantia_experiments.command
