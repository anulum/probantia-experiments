<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — changelog entry
-->

A launcher that keeps the record of a run can start a step without importing this package. The harness is declared as
the entry point `isolated-step` of the group `probantia.harnesses`, and `probantia_experiments.common.launch.start` is
what stands behind it. It takes plain values, runs the program with `run_step` and returns how it ended. When the
isolating process was ended from outside, it returns the ending `unobserved` instead of a refusal, because the program
had already started.
