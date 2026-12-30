<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — improvement reference
-->

# Improvement score

The `improvement` group of the [`probantia-experiments` command](command.md) decides whether one model improves on three alternatives. It reads the paired improvements of an experiment and a rule that was frozen before the experiment ran, and gives one of six outcomes with every number behind it.

```text
probantia-experiments improvement score COHORT
probantia-experiments improvement verify SCORE COHORT
```

`score` prints the score of a cohort document as one line of JSON. `verify` computes a recorded score again and names every place that differs. The [tutorial](../tutorials/first-score.md) goes through both. All cohorts on these pages and in the tests are synthetic; no real experiment has been scored.

## Words

- An *improvement* is a difference between two models on the same data: by how much the scored model was better than an alternative. It is negative where the model was worse.
- An *arm* is one part of a block, for example one kind of question. All arms count equally.
- A *block* is one repetition of all arms.
- An *epoch* is a period whose blocks share their conditions, for example one day or one session.

Blocks of one epoch are alike because of what they share. Counting them as independent would make an interval too narrow. The epoch is therefore the unit of inference: `K` eligible epochs give `K - 1` degrees of freedom, however many blocks they hold.

## The cohort document

The document is strict JSON of at most 16 MiB in the closed form of the schema `probantia_experiments.improvement_cohort.v1`, which the package ships as `schemas/improvement_cohort.v1.schema.json`. Decimal numbers travel as text, with at most 15 digits before the point and 40 after it, and are taken exactly.

| Member | Content |
| --- | --- |
| `schema_id` | `probantia_experiments.improvement_cohort.v1`. |
| `registration_sha256`, `planning_sha256` | The digests of the study's registration and of its planning record, as the author states them. The score repeats them. |
| `enrolment_complete` | Whether every epoch that was enrolled is listed. |
| `rule` | The frozen rule, below. |
| `epochs` | At most 1000 epochs, each with an `epoch_id` and at most 1000 `blocks`. An epoch that gave nothing is listed with no block; under a [frozen plan](study.md#the-results) it lists every planned block with its reason. |

The scorer reads values that were already averaged: one number for every alternative and arm of a block. The single measurements behind it are not in the document, so nothing about them is checked.

A block has a `block_id`, which is unique in its epoch. An eligible block has `excluded_for: null`, one value for every alternative and arm in `improvements`, and in `samples` the number of single measurements behind each arm or `null`. An excluded block states its reason as one word in `excluded_for` and has `null` in the other two: a block whose values are listed cannot be left out.

| Member of `rule` | Content |
| --- | --- |
| `unit` | The unit of the values, of the margin and of the width, as one word. |
| `margin` | The smallest improvement that matters in practice, above zero. |
| `alpha` | The error of each one-sided bound, above zero and below one half, with at most 12 decimals. |
| `interval_level` | The level of the two-sided interval whose width is judged, between zero and one, with at most 12 decimals. |
| `maximum_width` | The largest interval width that counts as precise, above zero. |
| `minimum_epochs` | The fewest eligible epochs that support a decision, at least two. |
| `minimum_eligible_blocks` | The fewest eligible blocks that make an epoch eligible, at least one. |
| `alternatives` | The names of exactly three alternatives. |
| `arms` | The names of the arms, at most 64. |

## The primary result

The value of a block is the equal mean of its arms, the value of an epoch the equal mean of its eligible blocks, and the estimate the equal mean of the eligible epochs. For every alternative, with the mean `m` and the standard deviation `s` of the `K` epoch values and the quantile `t` of Student's distribution with `K - 1` degrees of freedom:

- `lower_bound` is `m - t(1 - alpha) * s / sqrt(K)`, the end of a one-sided confidence interval;
- `width` is `2 * t((1 + interval_level) / 2) * s / sqrt(K)`, the width of a two-sided interval.

Every bound and width is then compared with its threshold. The relation is `above`, `below` or `within`; a number within `1e-12 * max(1, threshold)` of the threshold, edges included, is `within`, and nothing is concluded from it. The comparison takes the exact value of the reported number, never the copy in `display`.

The claim that the model improves on three alternatives is the claim that it improves on each of them. All three bounds have to pass, each at the level `alpha`, and the error of the joint claim is still at most `alpha`. This is an intersection-union test (R. L. Berger, Multiparameter Hypothesis Testing and Acceptance Sampling, *Technometrics* 24, 1982, 295–300).

## The outcome

The first line that applies is the outcome:

| Outcome | Applies when |
| --- | --- |
| `incomplete_enrolment` | The document says that enrolled epochs are missing. |
| `insufficient_support` | Fewer epochs are eligible than `minimum_epochs`. |
| `practically_established` | Every lower bound is above the margin. |
| `insufficient_precision` | At least one interval is wider than `maximum_width`. |
| `detected_below_margin` | Every lower bound is above zero. |
| `not_detected` | None of these. |

No outcome hides another fact. `conditions` states all five conditions beside the outcome, so an established improvement with a wide interval still shows `failed_precision: true`, and an incomplete cohort still shows where its bounds lie. `counts` has the epochs that were enrolled and are eligible, and the blocks that were enrolled, are eligible and are included; a block of an epoch that is left out is eligible and not included. `excluded` names every epoch that is left out and every excluded block with its reason. With fewer than two eligible epochs there is no spread and `components` is `null`.

`score` exits with 0 for each of the six outcomes. The outcome is in the report, not in the exit code.

## Secondary estimates

Three other estimates stand beside the primary result, which is complete before they are computed. Each names it by `primary_sha256` and `projection_sha256`, states its own epochs and blocks, and has the status `completed` or `failed`.

| Member | Estimate | Fails with |
| --- | --- | --- |
| `epoch_bootstrap` | The percentile interval of the mean at `interval_level` from 4000 resamples of whole epochs, drawn with SplitMix64. The seed is an arbitrary number, fixed for every cohort and stated in the score. The alternatives share the draws. | `insufficient_support` with fewer than two epochs. |
| `epoch_random_effects` | The variances between and within epochs from a one-way analysis of variance, also for epochs of different size. A negative estimate is cut to zero and marked. | `insufficient_support`; `one_block_per_epoch` when no epoch has a second block. |
| `pooled_samples` | The mean over all samples of all eligible blocks, also those of an epoch that is left out; its denominators count the epochs with such a block. | `no_eligible_block`; `sample_counts_not_supplied` when an eligible block does not state them. |

The pooled mean answers another question than the primary result: it lets the arms and epochs with the most samples decide, and it can have the opposite sign. The methods are described by B. Efron and R. J. Tibshirani (*An Introduction to the Bootstrap*, Chapman and Hall/CRC, 1994), S. R. Searle, G. Casella and C. E. McCulloch (*Variance Components*, Wiley, 1992) and G. L. Steele, D. Lea and C. H. Flood (Fast splittable pseudorandom number generators, OOPSLA 2014, 453–472).

## Numbers and digests

Sums, means and squares are exact. The quantile is computed for whole degrees of freedom from finite sums (Abramowitz and Stegun, *Handbook of Mathematical Functions*, 26.7.3 and 26.7.4) in decimal arithmetic of eighty digits, with an error below `1e-30`. Each result is then rounded once to the nearest binary64 number and written as the shortest text that reads back as this number. The score is therefore the same on every platform. `numeric_environment` names the interpreter and the machine that computed it, as the running process states them; `verify` checks only its form, because no number depends on it.

The score has two digests, each for its own purpose. Both are SHA-256 over the canonical form of [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785).

- `primary_sha256` identifies the whole primary result with every digit. Cite it when you mean this result and no other; it changes when any number changes.
- `projection_sha256` identifies the decision. It covers the primary result without this member and with the `relations` of each alternative in place of its component, so no mean, bound or width is in it. Another implementation whose last digits differ gets the same digest when it decided alike from the same document. It does not show that the numbers agree.

The score has the closed form of the schema `probantia_experiments.improvement_score.v1`, which the package ships as `schemas/improvement_score.v1.schema.json`.

## Checking a score

`verify` prints `confirmed` and exits with 0 when the recorded score is the score of the cohort. Otherwise it prints `differs`, exits with 5 and lists every place that differs with its meaning. The numeric environment may be any.

| Code | What differs |
| --- | --- |
| `alternative_set_incomplete` | The components are not those of the three alternatives. |
| `another_cohort` | The digest of the cohort, of its registration or of its planning record. |
| `component_inconsistent` | A number of an alternative or its copy for reading. |
| `conditions_inconsistent` | A condition of the rule, such as a failed precision that is not shown. |
| `counts_inconsistent` | A denominator. |
| `exclusions_inconsistent` | The epochs or blocks that were left out. |
| `inference_unit_not_epoch` | The unit of inference, its number or the degrees of freedom. |
| `invalid_environment` | A part of the numeric environment is no short text. |
| `invalid_value` | The document is no score, or a member with one possible value has another. |
| `missing_field` | A member is missing. |
| `outcome_inconsistent` | The outcome does not follow from the conditions. |
| `precedence_not_exact` | The order of the outcomes. |
| `primary_digest_mismatch` | The digest of the primary result. |
| `projection_digest_mismatch` | The digest of the decisions. |
| `relation_inconsistent` | How a bound or a width lies to its threshold. |
| `rule_inconsistent` | The rule is not the one of the cohort. |
| `secondary_inconsistent` | A secondary estimate or its denominators. |
| `secondary_not_bound_to_primary` | A secondary estimate names another primary result. |
| `unexpected_field` | A member that no score has. |

## Refusals

A document that breaks its form is refused with exit code 2 and one of these codes, and a file that cannot be read with exit code 3. The report names the file and the place, never the content.

| Code in the report | Exit code | Meaning |
| --- | --- | --- |
| `byte_order_mark` | 2 | The document starts with a byte order mark. |
| `document_too_large` | 2 | The document has more than 16 MiB. |
| `duplicate_key` | 2 | An object names a member twice. |
| `duplicate_name` | 2 | Two epochs, two blocks of an epoch, two arms or two alternatives have one name. |
| `file_unavailable` | 3 | The file cannot be opened or read. |
| `float_not_allowed` | 2 | A fraction stands as a number instead of as text. |
| `integer_out_of_range` | 2 | An integer is beyond the range that every JSON reader keeps exact. |
| `invalid_arguments` | 4 | The command was called with arguments that its usage does not know. |
| `invalid_unicode` | 2 | A text holds a lone surrogate. |
| `invalid_value` | 2 | A value has the right type and not the right form or size. |
| `missing_field` | 2 | A member is missing, for example an arm of the rule. |
| `nesting_too_deep` | 2 | The document is nested too deeply. |
| `non_finite_number` | 2 | A number is `NaN` or infinite. |
| `not_json` | 2 | The document is not one JSON value. |
| `not_regular_file` | 2 | The path is a link, a folder, a pipe, a socket or a device. |
| `not_single_link` | 2 | The file has a second name through which it could change. |
| `not_utf8` | 2 | The document is not UTF-8. |
| `too_many_members` | 2 | There are more epochs, blocks, arms or alternatives than permitted. |
| `unexpected_field` | 2 | A member that the form does not know, for example an arm that the rule does not name. |
| `values_of_excluded_block` | 2 | An excluded block has values or samples. |
| `wrong_type` | 2 | A value has another type. |

## What a score does not show

- **How the values came about.** The improvements, the numbers of samples and the reasons of exclusions are taken as stated. The values were averaged before they reached the document. Neither the data nor the forecasts behind them are read.
- **That the pairs are pairs.** An improvement is a paired difference only if both models were evaluated on the same data. Averaged values cannot show that. A confirmed score does not prove that the paired measurements really were paired.
- **That the epochs are independent.** Averaged values cannot show this either. Conditions that several epochs share, or data that occur in more than one of them, make the bound too good, and nothing in the document reveals it. Independence is taken as stated by whoever divided the study into epochs.
- **That the rule came first.** The digests of the registration and of the planning record are repeated, not looked up. Whether the rule in the document is the registered one, and whether every enrolled epoch is listed, has to be checked where these records are. A [study](study.md) compares both, and the reasons of the exclusions, with a frozen plan.
- **That the exclusions were fair.** They are counted and named. Blocks that were excluded after their values were seen bias every number here.
- **That the bound holds at its level.** It does when the epoch values are independent and their mean is close to a normal distribution. A trend over many epochs or a few extreme epochs break this, and a small number of epochs cannot show it.
- **Certainty from equal epochs.** When all epoch values are equal, the width is zero and the bound is the mean. That says something about the source of the values, for example that they were rounded or copied, and not that the improvement is exact.
- **Equality.** `not_detected` and `insufficient_precision` are no evidence that the models are equally good.
- **Anything beyond the comparison.** The outcome is about these three alternatives, under conditions like those of the enrolled epochs. It does not say that the model is true, why it is better or how it does with other data.
- **A result while data still arrive.** The rule holds for one analysis of the complete cohort. Whoever scores after every epoch and stops at the first good outcome has a larger error than `alpha`.

::: probantia_experiments.improvement

## The refusal of a document

::: probantia_experiments.refusal
