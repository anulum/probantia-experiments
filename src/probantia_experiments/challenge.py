# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — planted challenges
"""Find out by planted defects whether a check notices what it should.

A check that runs by itself is trusted for what its own tests hold, and its author has seen those.
A planted challenge is a set of files that the check has not seen. Some of them have a defect that
somebody planted. Which ones, and what the check has to show, is fixed before it answers:

.. code-block:: text

    probantia-experiments challenge seal DRAFT FILES NEW_FOLDER
    probantia-experiments challenge check BUNDLE
    probantia-experiments challenge score SET KEY ANSWERS

``seal`` writes a new folder. In it ``bundle/`` is what is handed over: ``set.json`` and every file
under the name of its digest, so that no name tells what a file is. ``key.json`` stays with the
planter until the answers stand. The set holds the digest of the key, so no other key fits later.

Files of one recipe are not independent of each other. The recipe is therefore what is counted, and
it is noticed only when the check refuses every file of it. An unanswered file counts against the
check. For every class of defects, and for the files without a defect, one question is decided by an
exact binomial tail:

``held``
    The check notices more than the share that was asked for, or raises fewer false alarms than are
    allowed: the opposite is refused at the level of the rule.
``failed``
    The rule is not met: that it is met is refused at the level divided by the number of questions.
``undecided``
    Neither of them, which is no permission.

The outcome is ``held`` only if every question is held, so no correction for their number is needed
there. A set in which even a check without a mistake could not hold is refused when it is sealed.

Examples
--------
>>> recipes_needed(Fraction(9, 10), Fraction(1, 20))
29
>>> [decide(right, 29, Fraction(9, 10), Fraction(1, 20), 2) for right in (29, 25, 20)]
['held', 'undecided', 'failed']
"""

from __future__ import annotations

import hashlib
import secrets
import sys
from bisect import bisect_left
from collections.abc import Iterable, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Literal, TextIO

from probantia_experiments._binomial_tails import at_least, at_most
from probantia_experiments._challenge_form import (
    KEY_SCHEMA,
    MAX_CASES,
    SET_SCHEMA,
    Answers,
    ChallengeRule,
    ChallengeSet,
    Kind,
    Terms,
    read_answers,
    read_draft,
    read_key,
    read_set,
)
from probantia_experiments._command_report import (
    FileFault,
    emit,
    fault,
    invalid_invocation,
    named_file,
    report,
)
from probantia_experiments._document_files import (
    MAX_DOCUMENT_BYTES,
    parse_document,
    read_document_file,
)
from probantia_experiments._new_files import synchronise, write_new
from probantia_experiments._strict_json import JsonValue, canonical_bytes, canonical_sha256
from probantia_experiments.refusal import DocumentError

__all__ = ["check", "decide", "main", "recipes_needed", "score", "seal"]

SCORE_SCHEMA = "probantia_experiments.planted_challenge_score.v1"
#: As many bytes as all cases of one set may have together; they are held in memory until all are read.
MAX_CASE_BYTES = 64 * 1024 * 1024

type Finding = Literal["held", "failed", "undecided"]

_USAGE = (
    "usage: probantia-experiments challenge seal DRAFT FILES NEW_FOLDER\n"
    "       probantia-experiments challenge check BUNDLE\n"
    "       probantia-experiments challenge score SET KEY ANSWERS\n"
    "seal writes the bundle that is handed over and the key that stays; check holds the files of\n"
    "a bundle against its set; score opens the key and decides what the answers show.\n"
    "Exit 0 done, whatever the outcome is, 2 refused, 3 unavailable file, 4 invalid invocation.\n"
)


def recipes_needed(share: Fraction, alpha: Fraction) -> int:
    """Return how many recipes a class needs before a check without a mistake can hold.

    Parameters
    ----------
    share : Fraction
        The share of the defects that has to be noticed, between 0 and 1. For the files without a
        defect it is what the allowed share of false alarms leaves.
    alpha : Fraction
        The level of the rule.

    Returns
    -------
    int
        The fewest recipes, or one more than a set can have when no set is large enough.
    """
    enough = bisect_left(range(1, MAX_CASES + 1), True, key=lambda recipes: share**recipes <= alpha)
    return enough + 1


def decide(right: int, recipes: int, share: Fraction, alpha: Fraction, questions: int) -> Finding:
    """Decide whether a check is right about more than a share of the recipes of a class.

    Parameters
    ----------
    right : int
        The recipes about which it is right.
    recipes : int
        All recipes of the class.
    share : Fraction
        The share that the rule asks for.
    alpha : Fraction
        The level of the rule, below one half.
    questions : int
        How many questions the set decides; the level of a failure is divided by it.

    Returns
    -------
    Finding
        ``held``, ``failed`` or ``undecided``.
    """
    if at_least(right, recipes, share) <= alpha:
        return "held"
    if at_most(right, recipes, share) * questions <= alpha:
        return "failed"
    return "undecided"


def _recipes(kinds: Iterable[Kind], rule: ChallengeRule) -> dict[str | None, set[str]]:
    """Return the recipes of every class of the rule, and under ``None`` those without a defect."""
    found: dict[str | None, set[str]] = {None: set()}
    found.update((name, set()) for name in rule.minimum_noticed)
    made: dict[str, str | None] = {}
    for kind in kinds:
        if kind.defect not in found:
            raise DocumentError("invalid_value", "a defect has a class that the rule does not name")
        if made.setdefault(kind.recipe, kind.defect) != kind.defect:
            raise DocumentError("invalid_value", "one recipe makes two kinds of cases")
        found[kind.defect].add(kind.recipe)
    _within_reach(found, rule)
    return found


def _share(rule: ChallengeRule, name: str | None) -> Fraction:
    """Return the share that a class asks for, or for ``None`` what the false alarms leave."""
    return 1 - rule.maximum_false_alarms if name is None else rule.minimum_noticed[name]


def _within_reach(recipes: Mapping[str | None, set[str]], rule: ChallengeRule) -> None:
    """Refuse a set in which a check without a mistake could not hold."""
    for name, made in recipes.items():
        needed = recipes_needed(_share(rule, name), rule.alpha)
        if len(made) < needed:
            kind = "without a defect" if name is None else "of one class"
            raise DocumentError(
                "too_few_recipes", f"{len(made)} recipes {kind}, and the rule needs {needed}"
            )


def _set_document(
    terms: Terms, cases: Sequence[str], commitment_sha256: str
) -> dict[str, JsonValue]:
    return {
        "schema_id": SET_SCHEMA,
        "name": terms.name,
        "subject": {"name": terms.subject_name, "sha256": terms.subject_sha256},
        "planter": terms.planter,
        "realiser": terms.realiser,
        "rule": terms.stated_rule,
        "cases": list(cases),
        "commitment_sha256": commitment_sha256,
    }


def _case(path: Path) -> bytes:
    data = read_document_file(path)
    if len(data) > MAX_DOCUMENT_BYTES:
        raise DocumentError("document_too_large", f"a case has over {MAX_DOCUMENT_BYTES} bytes")
    return data


def _write_folder(folder: Path, cases: Mapping[str, bytes], key: bytes, planted: bytes) -> None:
    """Write the key, the cases and at last the set, which says that the folder is complete."""
    bundle = folder / "bundle"
    try:
        folder.mkdir(mode=0o700)
    except FileExistsError:
        raise DocumentError("already_there", "every set has a new folder") from None
    write_new(folder / "key.json", key)
    for made in (bundle, bundle / "cases"):
        made.mkdir(mode=0o700)
    for digest, data in cases.items():
        write_new(bundle / "cases" / digest, data)
    synchronise(bundle / "cases")
    write_new(bundle / "set.json", planted)
    for written in (bundle, folder, folder.parent):
        synchronise(written)


def _seal(draft_file: Path, files: Path, folder: Path) -> tuple[ChallengeSet, str]:
    with named_file("DRAFT"):
        draft = read_draft(parse_document(read_document_file(draft_file)))
        _recipes(draft.files.values(), draft.terms.rule)
    cases: dict[str, bytes] = {}
    kinds: dict[str, Kind] = {}
    length = 0
    with named_file("FILES"):
        for name, kind in draft.files.items():
            data = _case(files / name)
            length += len(data)
            if length > MAX_CASE_BYTES:
                raise DocumentError(
                    "document_too_large", f"the cases have over {MAX_CASE_BYTES} bytes"
                )
            digest = hashlib.sha256(data).hexdigest()
            if digest in cases:
                raise DocumentError("duplicate_case", "two files have the same bytes")
            cases[digest], kinds[digest] = data, kind
    order = sorted(cases)
    stated: list[JsonValue] = [
        {"sha256": case, "recipe": kinds[case].recipe, "defect": kinds[case].defect}
        for case in order
    ]
    key: JsonValue = {"schema_id": KEY_SCHEMA, "salt": secrets.token_hex(32), "cases": stated}
    planted = _set_document(draft.terms, order, canonical_sha256(key))
    with named_file("NEW_FOLDER"):
        _write_folder(folder, cases, canonical_bytes(key), canonical_bytes(planted))
    return read_set(planted), canonical_sha256(planted)


def seal(draft: Path, files: Path, folder: Path) -> str:
    """Seal a challenge: write what is handed over, and beside it the key that stays.

    Parameters
    ----------
    draft : Path
        The draft, of the schema ``probantia_experiments.planted_challenge_draft.v1``.
    files : Path
        The folder with the files that the draft names.
    folder : Path
        A new folder. Its parent folder exists.

    Returns
    -------
    str
        The SHA-256 of the set. The folder is on the disk before it is returned.

    Notes
    -----
    A draft of another form, a class with too few recipes, two files with the same bytes and a
    folder that is there already raise :class:`~probantia_experiments.refusal.DocumentError`, a file
    that cannot be read or written ``OSError``. A folder without ``bundle/set.json`` is what an
    interrupted call left, and no challenge.
    """
    try:
        return _seal(draft, files, folder)[1]
    except FileFault as stopped:
        stopped.reraise()


def _check(bundle: Path) -> tuple[ChallengeSet, str]:
    with named_file("BUNDLE"):
        value = parse_document(read_document_file(bundle / "set.json"))
        planted = read_set(value)
        if sorted(entry.name for entry in (bundle / "cases").iterdir()) != list(planted.cases):
            raise DocumentError("cases_differ", "the folder holds other files than the set names")
        for case in planted.cases:
            if hashlib.sha256(_case(bundle / "cases" / case)).hexdigest() != case:
                raise DocumentError("cases_differ", "a file has other bytes than its name says")
    return planted, canonical_sha256(value)


def check(bundle: Path) -> str:
    """Hold the files of a bundle against its set, as whoever receives it does first.

    Parameters
    ----------
    bundle : Path
        The folder with ``set.json`` and ``cases/``.

    Returns
    -------
    str
        The SHA-256 of the set, which the answers have to name.

    Notes
    -----
    A set of another form, a file too many or too few, and a file with other bytes than its name
    says raise :class:`~probantia_experiments.refusal.DocumentError`, a bundle that cannot be read
    ``OSError``.
    """
    try:
        return _check(bundle)[1]
    except FileFault as stopped:
        stopped.reraise()


def _content(
    planted: ChallengeSet,
    kinds: Mapping[str, Kind],
    recipes: Mapping[str | None, set[str]],
    given: Answers,
) -> dict[str, JsonValue]:
    """Return the findings, for a key and answers that belong to the set."""
    rule = planted.terms.rule
    # A recipe is right only when every case of it is: refused with a defect, accepted without one.
    wrong = {
        kinds[case].recipe
        for case, answer in given.answers.items()
        if answer != ("accepted" if kinds[case].defect is None else "refused")
    }
    found: dict[str | None, dict[str, JsonValue]] = {}
    findings: list[Finding] = []
    for name, made in recipes.items():
        right = len(made - wrong)
        finding = decide(right, len(made), _share(rule, name), rule.alpha, len(recipes))
        findings.append(finding)
        listed: list[JsonValue] = [*sorted(made & wrong)]
        found[name] = {"recipes": len(made), "right": right, "wrong": listed, "finding": finding}
    return {
        "outcome": _outcome(findings),
        "without_defect": found.pop(None),
        "classes": {str(name): entry for name, entry in found.items()},
        "unanswered": sum(answer == "unanswered" for answer in given.answers.values()),
        "separate_runner": given.runner not in (planted.terms.planter, planted.terms.realiser),
    }


def _outcome(findings: Sequence[Finding]) -> Finding:
    if "failed" in findings:
        return "failed"
    return "undecided" if "undecided" in findings else "held"


def _scored(planted_file: Path, key_file: Path, answers_file: Path) -> dict[str, JsonValue]:
    with named_file("SET"):
        planted_value = parse_document(read_document_file(planted_file))
        planted = read_set(planted_value)
    with named_file("KEY"):
        key_value = parse_document(read_document_file(key_file))
        kinds = read_key(key_value)
        if canonical_sha256(key_value) != planted.commitment_sha256:
            raise DocumentError("another_key", "the set was sealed with another key")
        if sorted(kinds) != list(planted.cases):
            raise DocumentError("cases_differ", "the key has other cases than the set")
        recipes = _recipes(kinds.values(), planted.terms.rule)
    with named_file("ANSWERS"):
        answers_value = parse_document(read_document_file(answers_file))
        given = read_answers(answers_value)
        if given.set_sha256 != canonical_sha256(planted_value):
            raise DocumentError("another_set", "the answers belong to another set")
        if sorted(given.answers) != list(planted.cases):
            raise DocumentError("cases_differ", "the answers have other cases than the set")
    return {
        "schema_id": SCORE_SCHEMA,
        "status": "scored",
        "set_sha256": given.set_sha256,
        "commitment_sha256": planted.commitment_sha256,
        "answers_sha256": canonical_sha256(answers_value),
        **_content(planted, kinds, recipes, given),
    }


def score(planted: Path, key: Path, answers: Path) -> dict[str, JsonValue]:
    """Open the key and decide what the answers of the check show.

    Parameters
    ----------
    planted : Path
        The set that was handed over.
    key : Path
        The key that stayed with the planter.
    answers : Path
        What the check said about each case, of the schema
        ``probantia_experiments.planted_challenge_answers.v1``.

    Returns
    -------
    dict[str, JsonValue]
        The digests of the three documents, the outcome, what was found for each class and for the
        files without a defect, and whether somebody else than the planter ran the check.

    Notes
    -----
    A document of another form, a key that the set was not sealed with, answers to another set, and
    cases that differ raise :class:`~probantia_experiments.refusal.DocumentError`, a file that cannot
    be read ``OSError``. That the set was there before the answers, and the answers before the key
    was opened, is not visible in the documents; a registry of records with a proven order shows it.
    """
    try:
        return _scored(planted, key, answers)
    except FileFault as stopped:
        stopped.reraise()


def main(argv: Sequence[str] | None = None, *, output: TextIO | None = None) -> int:
    """Run the challenge command and print one JSON report.

    Parameters
    ----------
    argv : Sequence[str] | None
        ``seal DRAFT FILES NEW_FOLDER``, ``check BUNDLE`` or ``score SET KEY ANSWERS``; the process
        arguments when omitted. ``--help``, alone or after one of the three words, prints usage.
    output : TextIO | None
        Report destination, defaulting to standard output.

    Returns
    -------
    int
        Zero for a sealed challenge, a whole bundle and a score, whatever its outcome is; 2 when
        something is refused, 3 for a file that cannot be read or written and 4 for an invalid
        invocation. A report that cannot be written turns a lower code into 3. Help exits zero.

    Examples
    --------
    >>> main(["check"])
    {"code": "invalid_arguments", "status": "invalid_invocation"}
    4
    """
    stream = sys.stdout if output is None else output
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments in (["--help"], ["-h"]) or arguments[1:] in (["--help"], ["-h"]):
        return emit(stream, _USAGE, 0)
    try:
        match arguments:
            case ["seal", draft, files, folder]:
                sealed = _seal(Path(draft), Path(files), Path(folder))
                return report(stream, _said("sealed", *sealed), 0)
            case ["check", bundle]:
                return report(stream, _said("complete", *_check(Path(bundle))), 0)
            case ["score", planted, key, answers]:
                return report(stream, _scored(Path(planted), Path(key), Path(answers)), 0)
            case _:
                return invalid_invocation(stream)
    except FileFault as stopped:
        return fault(stream, stopped)


def _said(status: str, planted: ChallengeSet, digest: str) -> dict[str, JsonValue]:
    return {
        "status": status,
        "name": planted.terms.name,
        "cases": len(planted.cases),
        "set_sha256": digest,
        "commitment_sha256": planted.commitment_sha256,
    }
