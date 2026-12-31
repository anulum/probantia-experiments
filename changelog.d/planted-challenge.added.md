<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — changelog entry
-->

`probantia_experiments.challenge`, run as `probantia-experiments challenge seal`, `challenge check` and
`challenge score`, is the fourth capability of the package. It finds out by hidden defects whether a check notices them.
`seal` hands files over under their digests and keeps the key, whose digest the set holds. `score` opens the key and
decides by exact binomial tails for each class of defects, and for false alarms, whether the check held, failed or left
the question open. The recipe that made a file is what counts, and a set in which a check without a mistake could not
hold is refused. The five documents have the schemas `probantia_experiments.planted_challenge_draft.v1`, `_set.v1`,
`_key.v1`, `_answers.v1` and `_score.v1`. A score does not show the order in time of set, answers and key.
