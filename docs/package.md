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

Probantia Experiments is the repository of a part of the Probantia evidence programme. This package is a prototype with its first five capabilities: the harness that every experiment runs in, the score of a paired improvement of one model over three alternatives by a rule that was frozen before the experiment ran, the study that holds the results behind such a score against a frozen plan, the planted challenge that finds out whether a check notices hidden defects, and the study that asks whether a model that replaces a simulator knows where it holds. When finished, it will also hold the adapters of named experiments, a planted challenge for each of their checks and further scorers.

- `probantia_experiments.common.harness.run_step` runs a program as a step of an experiment. It refuses any frame but the one whose digest the experiment recorded, a changed document of the plan, a network that the frame does not declare and randomness that was not committed before the frame was sealed. It needs Linux on x86-64 or 64-bit ARM.
- `probantia_experiments.common.launch.start` is the same harness for a launcher that keeps the record of a run. Launchers find it by the entry point `isolated-step` of the group `probantia.harnesses`.
- `probantia_experiments.common.custody` keeps the secret of an experiment's randomness and releases it once, for the final frame.
- The command `probantia-experiments improvement score COHORT` reads the frozen rule and the values of every epoch from one JSON document and prints the score: a one-sided bound of Student's t and an interval width for each alternative with epochs as the unit of inference, one of six outcomes, every condition of the rule, the denominators and everything that was left out.
- The command `probantia-experiments improvement verify SCORE COHORT` computes a score again and names every place that differs. The numbers are the same on every platform.
- The commands `probantia-experiments study scorer [FILE]`, `study declare PLAN`, `study ask PLAN FOLDER` and `study compare PLAN FIRST SECOND` hold results against the plan of a study, account for every planned block and compare two results. The same answers come through the adapter protocol of Probantia Admission, so a package with a frozen plan can offer its study to a discovery loop.
- The commands `probantia-experiments challenge seal DRAFT FILES NEW_FOLDER`, `challenge check BUNDLE` and `challenge score SET KEY ANSWERS` hand files with and without planted defects to a check under their digests alone, and decide by exact binomial tails for each class of defects whether the check held, failed or left the question open.
- The commands `probantia-experiments boundary scorer [FILE]`, `boundary declare PLAN`, `boundary ask PLAN FOLDER`, `boundary score PLAN FOLDER` and `boundary compare PLAN FIRST SECOND` compare a boundary that was predicted before the training with trajectories of the simulator and of the model, without rounding, and keep apart whether the predictions came true, whether the model holds inside and whether it fails outside.
- The command `probantia-experiments describe` prints the declared state as one JSON report: the repository, the lifecycle, the prototype maturity, the implemented capabilities, no claim, the qualified and the planned record schemas, the public remote and the concept DOI.
- The package needs [Probantia Admission](https://github.com/anulum/probantia-admission), whose protocol a study answers, and the Python standard library.

A score reads values that were already averaged per arm, and takes them as stated. It does not show that they were measured as described, that the paired measurements really were paired, that the epochs are independent, that the rule was frozen in time or that nothing was left out. A study shows that results follow a plan, not that the plan is older than they are. A challenge speaks about the classes of defects that were planted, and does not show that its key was opened last. The plans, cohorts and challenges of the tests and the documentation are synthetic. The package makes no claim about any experiment. Source, documentation, the validation gates and the archived releases are in the repository at <https://github.com/anulum/probantia-experiments>. The licence is AGPL-3.0-or-later; a commercial licence is available.
