<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — changelog entry
-->

`probantia_experiments.improvement`, run as `probantia-experiments improvement score` and `improvement verify`, is the
second capability of the package. It scores the paired improvements of one model over three alternatives by a rule that
was frozen before the experiment: a one-sided bound of Student's t and an interval width with epochs as the unit of
inference, one of six outcomes in a fixed order, every condition behind the outcome, the denominators and all exclusions
with their reasons. Three secondary estimates stand beside the primary result and cannot change it. `verify` computes a
recorded score again and names every place that differs. The two documents have the schemas
`probantia_experiments.improvement_cohort.v1` and `probantia_experiments.improvement_score.v1`. The values are
averaged per arm before they are scored, and the pairing of the measurements, the independence of the epochs, the
exclusions and the digest of the registration are taken as stated.
