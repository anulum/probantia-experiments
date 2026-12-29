<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — repository foundation
-->

# Validation

This checkout's repository foundation is under qualification. Another repository's tests or coverage do not qualify it.

**Not qualified here:**

- any adapter schema;
- any inspector, challenge or scorer;
- the experiment harness, beyond what its section states;
- any experiment.

## Experiment harness

The implemented capability is the harness that every experiment runs in, `probantia_experiments.common.harness`, with the frame, the custody of a secret and the random numbers derived from it in the modules beside it.

**What its tests establish** (`tests/test_common_frame.py`, `tests/test_common_step.py`, `tests/test_common_launch.py`, `tests/test_common_custody.py`, `tests/test_common_randomness.py`):

- a frame with one other byte, a changed document of the plan and a pin of another form are refused before anything is interpreted or started;
- without a declared network, a step, its child and its grandchild reach neither a numeric address nor a local socket by name or by path, while the same program reaches all of them once the frame declares a network;
- the calls that could stand in for a socket are refused, also in the conventions of an older machine;
- where the kernel refuses the isolation, or reports a success that never happened, no step runs;
- a step sees its declared variables only, and no process of it outlives a normal end, a bound, an interrupted or a killed harness;
- a launcher is told each ending, both outputs and every refusal, and it is told that nobody saw the end of a step whose isolating process was killed;
- a secret is released once, whatever the order of the calls, with six requests at the same time, and when the process is ended at each step of a release;
- the random numbers equal vectors that another program computed, and a second derivation from the definition alone.

**Limits.** The tests ran on Linux with the restriction of unprivileged user namespaces that Ubuntu 24.04 sets. The harness isolates the network and the processes of a step, not its files, its memory or its processor time. It cannot tell whether two names belong to two people. No experiment has run in it.

## Maintained scope

The Python repository controls and their dedicated tests are enrolled in:

- Ruff linting and formatting;
- strict mypy;
- native NumPy-style documentation;
- statement and branch coverage.

**Coverage target:** full meaningful coverage of every maintained source file.

**Test surface:** each repository control exposes a public entry point tested on both success and refusal paths.

## Local and CI entry points

- **Environment:** the selected interpreter and hash-locked dependencies in [Contributing](CONTRIBUTING.md).
- **Named make targets:** inspect their declared local scopes only.
- **Full runs:** full `make ci` and `make preflight` belong in CI or in an admitted pre-push environment.
- **Partial preflight:** records omitted checks as not run and never clears whole-repository acceptance.
- **Public CI:** runs on public material only.

## Evidence limits

- **Inspection.** A passing inspection shows integrity and completeness, not domain correctness.
- **Workflows.** A static workflow policy check is not hosted execution.

**The maintained repository controls do not establish:**

- domain correctness;
- a package release;
- hosted acceptance.
