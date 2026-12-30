<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — changelog entry
-->

`probantia_experiments.study`, run as `probantia-experiments study scorer`, `study declare`, `study ask` and
`study compare`, is the third capability of the package. A plan that is frozen before a study states the rule, the
scorer by its digest, every planned block and every reason for which a block may be left out. Results that depart from
it are refused on the first of eleven grounds. For the others the study names the state of every planned block and the
outcome of the score, and says whether two results came to the same decisions. It answers through the adapter protocol
of `probantia-admission`, which the package needs from now on. The plan has the schema
`probantia_experiments.improvement_plan.v1`. That a plan is older than the results is not shown by a study.
