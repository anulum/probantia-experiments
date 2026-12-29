<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — changelog entry
-->

`probantia_experiments.common` is the harness that every experiment runs in, and the first capability of the package.
`run_step` runs a program under one frozen frame and refuses a frame with another digest than the recorded one, a
changed document of the plan, and a frame with randomness whose secret is not released. A step has no network unless the
frame declares one: it runs in a network and a process namespace of its own, a filter of system calls refuses it every
new socket, and the isolation is proved before the step starts. Its time and its output are bounded, its environment is
the declared one, and no process of it outlives the call. `commit_secret` and `release_secret` keep the secret of an
experiment's randomness and release it once, for the final frame, also when the custodian's process ends in between.
Named streams of random numbers follow from the secret by a documented derivation. The harness needs Linux on x86-64 or
64-bit ARM. It does not isolate files, memory or processor time. `make benchmarks` times the check of a frame and the
start of a step.
