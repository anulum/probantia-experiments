<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — challenge reference
-->

# Planted challenge

A check that runs by itself is trusted for the defects that its own tests hold, and its author has seen those. A planted challenge asks whether it also notices defects that it has not seen: files, some of them with a planted defect, whose key is fixed by a digest before the check answers.

```text
probantia-experiments challenge seal DRAFT FILES NEW_FOLDER
probantia-experiments challenge check BUNDLE
probantia-experiments challenge score SET KEY ANSWERS
```

`seal` turns a draft and its files into what is handed over and a key that stays. `check` is for whoever receives the files. `score` opens the key and decides what the answers show. The [tutorial](../tutorials/first-challenge.md) goes through all three. The challenges on these pages and in the tests are made up; no check of an experiment has been tested by one yet.

## What is sealed

`seal` writes one new folder:

| File | For whom | Content |
| --- | --- | --- |
| `bundle/set.json` | the check | the terms, the digest of every file and the digest of the key |
| `bundle/cases/` | the check | every file under the SHA-256 of its bytes as its name |
| `key.json` | the planter, until the answers stand | for every file the recipe that made it, and the class of its defect or `null` |

A file has no other name than its digest, and the set lists the digests in ascending order, so neither a name nor a place tells what a file is. The set says how many files there are and which classes of defects the rule names. How many files have a defect, and which, stands in the key alone. The key holds 32 random bytes, so nobody can guess it from its digest.

Only the owner can open the folder. `set.json` is written last: a folder without it is what an interrupted call left, and no challenge.

## The draft

The draft is strict JSON of at most 16 MiB in the closed form of the schema `probantia_experiments.planted_challenge_draft.v1`.

| Member | Content |
| --- | --- |
| `schema_id` | `probantia_experiments.planted_challenge_draft.v1`. |
| `name` | The name of the challenge: at most 64 letters, digits, points, underscores and hyphens, the first a letter or a digit. |
| `subject` | The check that is tested, by its `name` and by `sha256`, the digest of the distribution that will answer. |
| `planter`, `realiser` | Who planted the defects and keeps the key, and who made the files. |
| `rule` | What the check has to show; see below. |
| `files` | At most 10 000 files, each with the name `file` in the folder FILES, the `recipe` that made it, and `defect`, a class of the rule or `null`. |

A file has at most 16 MiB, and all of them together have at most 64 MiB. Two files with the same bytes are refused.

The rule has three members. All shares are decimal texts with at most four decimals.

| Member | Content |
| --- | --- |
| `alpha` | The level of every question, below one half. |
| `minimum_noticed` | One to 64 classes of defects, each with the share of its recipes that the check has to notice at least. |
| `maximum_false_alarms` | The largest share of recipes without a defect that the check may refuse. |

## What is counted

Files that one recipe made are not independent of each other. The recipe is therefore the unit: the check is right about a recipe with a defect when it refuses every file of it, and about one without a defect when it accepts every file. A recipe makes one kind of files.

Each class, and the recipes without a defect, is one question. Its finding comes from the exact binomial distribution, computed with whole numbers, so that every platform finds the same. That a class never holds and fails, and that one more right recipe never lowers a finding, is [proved](../proofs.md):

- `held`: were the share of right recipes no larger than the rule asks for, so many right ones or more would have a probability of at most `alpha`;
- `failed`: were the share as large as the rule asks for, so few right ones or fewer would have a probability of at most `alpha` divided by the number of questions;
- `undecided`: neither.

For the recipes without a defect the share is what `maximum_false_alarms` leaves. The outcome of the challenge is `failed` when one question failed and `held` when all of them held. All have to hold, so their number needs no correction there. An outcome that is `undecided` is no permission.

A check without a mistake needs enough recipes to hold at all. At a level of 0.05 a class needs 5 recipes for a share of 0.5, 14 for 0.8 and 29 for 0.9. A draft with fewer is refused with `too_few_recipes`, and the detail says how many are needed.

## The answers

Whoever runs the check writes down what it did with every file, in the form of `probantia_experiments.planted_challenge_answers.v1`: `set_sha256` as `check` prints it, the `runner`, and in `answers` for every `sha256` one `answer`: `refused`, `accepted`, or `unanswered` when the check did neither. An unanswered file counts against the check.

## The score

| Member | Content |
| --- | --- |
| `outcome` | `held`, `failed` or `undecided`. |
| `classes`, `without_defect` | For each question the number of `recipes`, how many of them are `right`, the names of those that are `wrong`, and the `finding`. |
| `unanswered` | The number of files without an answer. |
| `separate_runner` | Whether the runner is neither the planter nor the realiser. |
| `set_sha256`, `commitment_sha256`, `answers_sha256` | The digests of the canonical forms of the three documents. |

The score of a challenge that one party planted, made and answered itself says little, and `separate_runner` is false in it. Compare the names yourself: the package cannot know who stands behind them.

## What a score does not show

- **The order in time.** The documents bind each other by digests, and no digest says when it was made. That the set was there before the answers, and the answers before the key was opened, has to be shown by a registry of records.
- **Other defects.** A challenge speaks about the classes of its rule and about recipes like those that were planted.
- **A second use.** Once the key is open, the files are tests like any others. A new question needs a new challenge.

## Exit codes and refusals

`0` for a sealed challenge, a whole bundle and a score, whatever its outcome is; `2` when something is refused, `3` for a file that cannot be read or written, `4` for an invalid invocation. A refusal names the file as the usage does, with a stable code:

| Code | Meaning |
| --- | --- |
| `already_there` | The new folder exists. |
| `another_key`, `another_set` | The set was sealed with another key, or the answers belong to another set. |
| `cases_differ` | A bundle, a key or answers have other files than the set. |
| `duplicate_case` | Two files have the same bytes. |
| `too_few_recipes` | A check without a mistake could not hold. |

The other codes are those of the [improvement reference](improvement.md#refusals).

## Python interface

::: probantia_experiments.challenge
