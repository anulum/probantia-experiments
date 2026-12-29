<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — package description
-->

# Probantia Experiments

Probantia Experiments is the repository of a part of the Probantia evidence programme. This package is a prototype with its first capability: the harness that every experiment runs in. When finished, it will also hold adapters that inspect an experiment's inputs and outputs, planted challenges and forecast scorers.

- `probantia_experiments.common.harness.run_step` runs a program as a step of an experiment. It refuses any frame but the one whose digest the experiment recorded, a changed document of the plan, a network that the frame does not declare and randomness that was not committed before the frame was sealed. It needs Linux on x86-64 or 64-bit ARM.
- `probantia_experiments.common.launch.start` is the same harness for a launcher that keeps the record of a run. Launchers find it by the entry point `isolated-step` of the group `probantia.harnesses`.
- `probantia_experiments.common.custody` keeps the secret of an experiment's randomness and releases it once, for the final frame.
- The command `probantia-experiments describe` prints the declared design as one JSON report: the repository, the lifecycle, the prototype maturity, the implemented capability, no claim, the four planned record schemas, the public remote and the concept DOI. It exits 0 when described, 2 when the packaged descriptor is refused, 3 when it is unavailable or the report cannot be written and 4 for an invalid invocation.
- The planned record schemas are declarations, not registered or qualified formats.

The package makes no claim about any result of the planned capabilities. Source, documentation, the validation gates and the archived releases are in the repository at <https://github.com/anulum/probantia-experiments>. The licence is AGPL-3.0-or-later; a commercial licence is available.
