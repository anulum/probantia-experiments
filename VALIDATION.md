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
- any inspector;
- the experiment harness, the improvement score, the improvement study, the planted challenge and the validity boundary, beyond what their sections state;
- any experiment.

## Experiment harness

The first implemented capability is the harness that every experiment runs in, `probantia_experiments.common.harness`, with the frame, the custody of a secret and the random numbers derived from it in the modules beside it.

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

## Improvement score

The second implemented capability is the score of a paired improvement over three alternatives, `probantia_experiments.improvement`, run as `probantia-experiments improvement score|verify` through the command module `probantia_experiments.command`.

**What its tests establish** (`tests/test_improvement.py`, `tests/test_improvement_command.py`, `tests/test_improvement_form.py`, `tests/test_improvement_properties.py`, `tests/test_improvement_score_schema.py`, `tests/test_student_quantiles.py`, `tests/test_strict_json.py`):

- the quantiles of Student's t round to every value taken from a published table, agree with their closed forms for one, two and four degrees of freedom and with an integration of the density that shares no formula with the package, and the stated error encloses the root at the edges of the permitted range;
- each of the six outcomes is reached, the first condition that holds decides, and the conditions behind it stay visible;
- the edges of the band around a threshold belong to the band;
- one alternative that does not pass is enough to prevent the outcome, whichever of the three it is;
- an epoch counts once, whatever its number of blocks, and every epoch and block that is left out is named and counted;
- the bootstrap equals a second program that draws the same resamples, and the variances equal an analysis of variance that was worked out by hand, also for epochs of different size;
- over generated cohorts, means and spreads agree with the standard library's statistics, and the order of epochs and blocks decides nothing;
- the reader and the hosted JSON Schema give one answer to each listed fault, except for the rules that the schema's description leaves to the reader;
- the schema of a score refuses a wrong value at every place of one, an incomplete set of alternatives and a secondary estimate that neither is complete nor says why not;
- every altered place of a recorded score is named with its meaning.

**Limits.** All cohorts of the tests are synthetic; no real experiment has been scored. The scorer reads values that were already averaged per arm. A confirmed score is the right computation from its document. Averaged values establish neither the pairing of the measurements nor the independence of the epochs; both are taken as stated. A score also does not show that the values, the exclusions or the time of the registration are as stated, or that the means of the epochs are close enough to a normal distribution for the bound to hold at its level. The reference page, `docs/api/improvement.md`, lists what a score does not show.

## Improvement study

The third implemented capability is the study that holds results against a frozen plan, `probantia_experiments.study`, run as `probantia-experiments study scorer|declare|ask|compare` through the command module.

**What its tests establish** (`tests/test_study.py`, `tests/test_study_command.py`, `tests/test_study_plan.py`, `tests/test_study_properties.py`):

- results that depart from the plan are refused on each ground of the closed list, and of any two grounds the first in the list is named;
- every planned block has a state, and a reason unless it was scored; over generated plans and results the number of scored blocks is that of the score, and the outcome is the outcome of the score;
- over generated plans, results in which one planned block is not listed, or one more is, are refused;
- a recorded score is accepted only when it is the score of the cohort beside it;
- a plan that was frozen with another scorer is refused, and the digest of the scorer changes with every source file of the package and with nothing else;
- two results agree when the states and the decisions are the same, whatever the other numbers are, and refused results are never compared;
- the check of the adapter protocol finds no fault in the answers about sound and refused results;
- the reader of the plan and the hosted JSON Schema give one answer to each listed fault, except for the rules that the schema's description leaves to the reader.

**Limits.** Every plan and every result of the tests is synthetic; no study has run. A study compares two documents. It does not show that the plan is older than the values, that the stated reasons are true, that the installed source files are the ones that ran, or anything that a score does not show. The reference page, `docs/api/study.md`, lists the limits.

## Planted challenge

The fourth implemented capability is the planted challenge, `probantia_experiments.challenge`, run as `probantia-experiments challenge seal|check|score` through the command module.

**What its tests establish** (`tests/test_binomial_tails.py`, `tests/test_challenge.py`, `tests/test_challenge_command.py`, `tests/test_challenge_form.py`, `tests/test_challenge_properties.py`):

- what is handed over names each file by its digest, in ascending order, and holds no name of a file or a recipe;
- the key is bound by the digest of its canonical form, every key has random bytes of its own, and a key, answers or files that belong to another set are refused;
- over generated numbers both tails are the sums of probabilities that are added up trial by trial;
- one more right recipe never lowers a finding, and no number of right recipes refuses both hypotheses at a level below one half;
- a class has enough recipes exactly when a check without a mistake can hold, and a draft with fewer is refused;
- over generated challenges and answers the counts, the findings and the outcome are those that the tests compute themselves; a recipe with one wrong file is wrong, and an unanswered file counts against the check;
- the readers and the hosted JSON Schemas give one answer to each listed fault, except for the rules that the descriptions of the schemas leave to the readers.

**Limits.** Every challenge of the tests is made up; no check of an experiment has been tested by one. A score speaks about the classes and the recipes that were planted. It does not show that the set is older than the answers or that the key was opened last, or that the parties are who they say. The reference page, `docs/api/challenge.md`, lists the limits.

## Validity boundary

The fifth implemented capability is the study of a predicted validity boundary, `probantia_experiments.boundary`, run as `probantia-experiments boundary scorer|declare|ask|score|compare` through the command module.

**What its tests establish** (`tests/test_boundary.py`, `tests/test_boundary_form.py`):

- an error that lies exactly on its limit passes, and the next binary64 number fails; an event may come as many steps earlier or later as the plan allows, and not one more;
- the three answers are those of a second statement of the rules for every combination of passed, failed and missing points;
- a failed attempt is an observed failure even without a reference, and an incomplete one shows nothing;
- each ground of refusal has a case, a file that says something else than its state among them;
- a trajectory gives back every bit that was written, and the mean of the squares is the exact one over drawn numbers, the greatest and the smallest included;
- a replay agrees within the tolerance of the plan from either side, and not beyond it;
- the check of the adapter protocol finds no fault, and the readers and the hosted JSON Schemas refuse the same documents, except for the rules that the descriptions leave to the reader.

**Limits.** Every trajectory of the tests is made up; no model of an experiment has been studied. A supported boundary does not show that the plan is older than the model, that the rollouts come from the stated model, or that the model holds between the points. The reference page, `docs/api/boundary.md`, lists the limits.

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

**Proved statements.** Fourteen statements about the canonical form, integers, exit codes, the packaged descriptor and the decision of a planted challenge are proved with Lean, and the tests compare the package with the proved functions on 802 cases. The page `docs/proofs.md` names each statement and what stays outside.

**The maintained repository controls do not establish:**

- domain correctness;
- a package release;
- hosted acceptance.
