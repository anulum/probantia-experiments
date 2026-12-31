# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — time the strict JSON functions, the harness, the score, both studies and a challenge beside the standard library
"""Time the strict JSON functions, the check of a frame, the start of a step, the score, both studies and a challenge beside the standard library.

Every row is one operation with one implementation on one fixed document. The two implementations are not equivalent:
the strict reader also refuses duplicate names, fractions, unpaired surrogates and deep nesting, and the canonical writer orders
names by UTF-16 code unit. The check of a frame compares its digest with the pin before it reads it and holds every field to the
rules of a frame, where the standard library only reads the same files and takes their digests. The start of a step checks the
frame, isolates three processes and proves the isolation, where the standard library only starts the same program. The score
decides on a cohort; beside it stand the mean improvements from the standard library, without a check, a bound, a secondary
estimate or a digest. A study is asked what became of every planned block of its results; beside it the standard library reads
the same two documents and compares their names. A planted challenge is scored with its three documents; beside it the standard
library reads them and counts the right recipes, without a check, a digest or a decision. A predicted boundary is compared with
trajectories; beside it the standard library takes the root mean square errors in binary64, without a digest, a rule of a
trajectory or an event. The pair shows what that work costs; it is no comparison of products.

The report records the command, the processors the process may use, the load, the frequency governor, the hardware and the
versions. It states ``isolated: false``: neither a hosted runner nor a shared workstation keeps other work away. A
figure from one report is valid for that report only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import struct
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path
from typing import Any

from probantia_admission.adapter import bundle_at

from command_runner import ChildUnavailableError, run_child
from probantia_experiments import __version__
from probantia_experiments._strict_json import (
    JsonValue,
    canonical_bytes,
    canonical_sha256,
    parse_strict,
)
from probantia_experiments.boundary import BoundaryStudy
from probantia_experiments.challenge import score as challenge_score
from probantia_experiments.common.frame import read_frame
from probantia_experiments.common.harness import Limits, run_step
from probantia_experiments.improvement import score
from probantia_experiments.study import ImprovementStudy, scorer_sha256

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "json-timing-report.v1"
#: The number of records in each document, and of documents in each frame.
RECORDS = (1, 16, 256)
#: The number of epochs in each cohort; an experiment has tens of them and not hundreds.
EPOCHS = (3, 12, 48)
#: The recipes of each kind in each challenge: as few as can hold at one half and at nine tenths, and many.
RECIPES = (5, 29, 256)
#: The steps of each trajectory of a predicted boundary.
STEPS = (40, 200, 1000)
MAX_BYTES = 1 << 20
#: The program of a step: it does nothing.
PROGRAM = ("/usr/bin/true",)
CPU_INFORMATION = Path("/proc/cpuinfo")
GOVERNOR = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor")


@dataclass(frozen=True)
class Operation:
    """One timed call.

    Parameters
    ----------
    name : str
        What the call does: ``read``, ``write``, ``check``, ``score``, ``ask``, ``decide``,
        ``compare`` or ``start``.
    implementation : str
        ``package`` or ``standard library``.
    document_bytes : int
        The size of the document in its canonical form; for ``check`` and ``start`` that of the frame
        with every document it lists, and for ``ask``, ``decide`` and ``compare`` that
        of all files that are read.
    call : collections.abc.Callable
        The call without arguments; its result is discarded.
    """

    name: str
    implementation: str
    document_bytes: int
    call: Callable[[], object]


def document(records: int) -> JsonValue:
    """Return a fixed document of plain records, the same on every machine.

    Parameters
    ----------
    records : int
        The number of records.

    Returns
    -------
    JsonValue
        An object with a list of records of names, integers, flags and short text.
    """
    return {
        "records": [
            {
                "index": index,
                "name": f"record-{index:05d}",
                "signed": index % 3 == 0,
                "note": "measured at 20 °C",
                "parents": [index - 1, index - 2] if index > 1 else None,
            }
            for index in range(records)
        ]
    }


def cohort(epochs: int) -> JsonValue:
    """Return a fixed cohort with two blocks in every epoch, the same on every machine.

    Parameters
    ----------
    epochs : int
        The number of epochs.

    Returns
    -------
    JsonValue
        A sound cohort document whose values differ between epochs and blocks.
    """
    alternatives = ("constant", "trend", "last_value")

    def block(epoch: int, number: int) -> JsonValue:
        by_arm: JsonValue = {
            "short": f"0.{10 + epoch % 3}{number}",
            "long": f"0.{8 + epoch % 5:02d}7",
        }
        return {
            "block_id": f"block-{number}",
            "excluded_for": None,
            "improvements": dict.fromkeys(alternatives, by_arm),
            "samples": {"short": 240, "long": 80},
        }

    return {
        "schema_id": "probantia_experiments.improvement_cohort.v1",
        "registration_sha256": "1" * 64,
        "planning_sha256": "2" * 64,
        "enrolment_complete": True,
        "rule": {
            "unit": "bits_per_question",
            "margin": "0.03",
            "alpha": "0.05",
            "interval_level": "0.95",
            "maximum_width": "0.2",
            "minimum_epochs": 3,
            "minimum_eligible_blocks": 1,
            "alternatives": [*alternatives],
            "arms": ["short", "long"],
        },
        "epochs": [
            {"epoch_id": f"epoch-{index}", "blocks": [block(index, number) for number in (1, 2)]}
            for index in range(epochs)
        ],
    }


def package_means(data: bytes) -> dict[str, float]:
    """Return the mean improvement over each alternative from the package's complete score.

    Parameters
    ----------
    data : bytes
        A cohort document.

    Returns
    -------
    dict
        The mean by the name of the alternative.
    """
    primary: Any = score(data)["primary"]
    return {name: float(one["mean"]) for name, one in primary["components"].items()}


def standard_means(data: bytes) -> dict[str, float]:
    """Return the same means with the standard library alone.

    Parameters
    ----------
    data : bytes
        A cohort document in which every epoch has the same number of blocks and arms.

    Returns
    -------
    dict
        The mean by the name of the alternative.
    """
    document = json.loads(data)
    values: dict[str, list[Fraction]] = {name: [] for name in document["rule"]["alternatives"]}
    for epoch in document["epochs"]:
        for one in epoch["blocks"]:
            for name, by_arm in one["improvements"].items():
                values[name] += [Fraction(value) for value in by_arm.values()]
    return {name: float(statistics.mean(numbers)) for name, numbers in values.items()}


def frozen_plan(document: Any) -> JsonValue:
    """Return the plan of a study that a cohort follows, frozen with the installed scorer.

    Parameters
    ----------
    document : Any
        A sound cohort document.

    Returns
    -------
    JsonValue
        A sound plan with the rule, the epochs and the blocks of the cohort.
    """
    return {
        "schema_id": "probantia_experiments.improvement_plan.v1",
        "name": "timing",
        "earlier_freeze_sha256s": [],
        "registration_sha256": document["registration_sha256"],
        "planning_sha256": document["planning_sha256"],
        "scorer_sha256": scorer_sha256(),
        "rule": document["rule"],
        "epochs": [
            {
                "epoch_id": epoch["epoch_id"],
                "block_ids": [one["block_id"] for one in epoch["blocks"]],
            }
            for epoch in document["epochs"]
        ],
        "exclusions": [{"reason": "reading_failed", "state": "missing"}],
    }


def package_states(study: ImprovementStudy, folder: Path) -> dict[str, str]:
    """Return what the study says became of every planned block.

    Parameters
    ----------
    study : ImprovementStudy
        The study with its plan.
    folder : pathlib.Path
        The folder of the results.

    Returns
    -------
    dict
        The state by the name of the block.
    """
    return {one.unit: one.state for one in study.inspect(bundle_at(folder)).units}


def standard_states(plan: Path, folder: Path) -> dict[str, str]:
    """Return the same states with the standard library alone.

    Parameters
    ----------
    plan : pathlib.Path
        The document of the plan.
    folder : pathlib.Path
        The folder of complete results in which every block was scored or stands with its reason.

    Returns
    -------
    dict
        The state by the name of the block.
    """
    planned, found = (json.loads(one.read_bytes()) for one in (plan, folder / "cohort.json"))
    meaning = {one["reason"]: one["state"] for one in planned["exclusions"]}
    return {
        f"{epoch['epoch_id']}/{name}": meaning.get(block["excluded_for"], "scored")
        for epoch, listed in zip(planned["epochs"], found["epochs"], strict=True)
        for name, block in zip(epoch["block_ids"], listed["blocks"], strict=True)
    }


def challenge(folder: Path, recipes: int) -> tuple[Path, Path, Path]:
    """Write a sealed challenge with the answers of a check without a mistake, the same on every machine.

    Parameters
    ----------
    folder : pathlib.Path
        An empty folder for the three documents.
    recipes : int
        The number of recipes with a defect, and of those without one.

    Returns
    -------
    tuple of three pathlib.Path
        The set, its key and the answers. The files of the cases are not needed for a score.
    """
    prefix = "probantia_experiments.planted_challenge_"
    recipe = {
        hashlib.sha256(name.encode()).hexdigest(): name
        for name in (f"{kind}-{at}" for kind in ("sound", "defect") for at in range(recipes))
    }
    cases = sorted(recipe)
    planted = [recipe[case].startswith("defect") for case in cases]
    key: JsonValue = {
        "schema_id": f"{prefix}key.v1",
        "salt": "5" * 64,
        "cases": [
            {"sha256": case, "recipe": recipe[case], "defect": "planted" if bad else None}
            for case, bad in zip(cases, planted, strict=True)
        ],
    }
    named: list[JsonValue] = [*cases]
    sealed: JsonValue = {
        "schema_id": f"{prefix}set.v1",
        "name": "timing",
        "subject": {"name": "timing", "sha256": "a" * 64},
        "planter": "planter",
        "realiser": "realiser",
        "rule": {
            "alpha": "0.05",
            "maximum_false_alarms": "0.5",
            "minimum_noticed": {"planted": "0.5"},
        },
        "cases": named,
        "commitment_sha256": canonical_sha256(key),
    }
    answers: JsonValue = {
        "schema_id": f"{prefix}answers.v1",
        "set_sha256": canonical_sha256(sealed),
        "runner": "runner",
        "answers": [
            {"sha256": case, "answer": "refused" if bad else "accepted"}
            for case, bad in zip(cases, planted, strict=True)
        ],
    }
    paths = (folder / "set.json", folder / "key.json", folder / "answers.json")
    for path, document in zip(paths, (sealed, key, answers), strict=True):
        path.write_bytes(canonical_bytes(document))
    return paths


def package_right(sealed: Path, key: Path, answers: Path) -> dict[str, int]:
    """Return about how many recipes a check was right, from the score of the package.

    Parameters
    ----------
    sealed, key, answers : pathlib.Path
        The three documents of a challenge.

    Returns
    -------
    dict
        The number of right recipes by the class, with ``sound`` for those without a defect.
    """
    found: Any = challenge_score(sealed, key, answers)
    classes = {name: entry["right"] for name, entry in found["classes"].items()}
    return {**classes, "sound": found["without_defect"]["right"]}


def standard_right(sealed: Path, key: Path, answers: Path) -> dict[str, int]:
    """Return the same numbers with the standard library alone.

    Parameters
    ----------
    sealed, key, answers : pathlib.Path
        The three documents of a challenge in which every recipe made one file.

    Returns
    -------
    dict
        The number of right recipes by the class, with ``sound`` for those without a defect.
    """
    rule, kinds, said = (json.loads(one.read_bytes()) for one in (sealed, key, answers))
    right = {**dict.fromkeys(rule["rule"]["minimum_noticed"], 0), "sound": 0}
    for one, given in zip(kinds["cases"], said["answers"], strict=True):
        wanted = "refused" if one["defect"] else "accepted"
        right[one["defect"] or "sound"] += given["answer"] == wanted
    return right


def boundary(folder: Path, steps: int) -> tuple[Path, Path]:
    """Write a predicted boundary with two points inside and two outside, the same on every machine.

    Parameters
    ----------
    folder : pathlib.Path
        An empty folder for the plan and the results.
    steps : int
        The number of steps of each trajectory; every tenth has an event.

    Returns
    -------
    tuple of pathlib.Path
        The plan, frozen with the installed scorer, and the folder of the results. The rollouts
        inside are a thousandth away from the reference, and those outside three.
    """
    prefix = "probantia_experiments.boundary_"
    regions = {"in-1": "inside", "in-2": "inside", "out-1": "outside", "out-2": "outside"}
    channel: dict[str, JsonValue] = {"name": "level", "limit": "2", "replay_atol": "0"}
    plan: JsonValue = {
        "schema_id": f"{prefix}plan.v1",
        "name": "timed-boundary",
        "earlier_freeze_sha256s": [],
        "scorer_sha256": scorer_sha256(),
        "steps": steps,
        "channels": [channel],
        "event": {"channel": "level", "reset": "0", "peak": "50", "greatest_shift": 1},
        "replay_rtol": "0",
        "points": [
            {
                "name": name,
                "region": region,
                "prediction": "pass" if region == "inside" else "fail",
            }
            for name, region in regions.items()
        ],
        "required_inside_passes": 2,
    }

    def trajectory(away: float) -> bytes:
        return b"".join(
            struct.pack("<dB", 0.0 if at % 10 == 9 else at % 10 / 7 + away, at % 10 == 9)
            for at in range(steps)
        )

    results = folder / "results"
    points: list[JsonValue] = []
    for name, region in regions.items():
        point: dict[str, JsonValue] = {"name": name}
        for kind, away in (("reference", 0.0), ("rollout", 0.001 if region == "inside" else 3.0)):
            data = trajectory(away)
            (results / kind).mkdir(parents=True, exist_ok=True)
            (results / kind / name).write_bytes(data)
            point[kind] = {"state": "complete", "sha256": hashlib.sha256(data).hexdigest()}
        points.append(point)
    attempts: JsonValue = {
        "schema_id": f"{prefix}attempts.v1",
        "model_sha256": hashlib.sha256(b"model").hexdigest(),
        "report_sha256": hashlib.sha256(b"report").hexdigest(),
        "points": points,
    }
    (results / "attempts.json").write_bytes(canonical_bytes(attempts))
    path = folder / "plan.json"
    path.write_bytes(canonical_bytes(plan))
    return path, results


def package_results(study: BoundaryStudy, results: Path) -> dict[str, str | None]:
    """Return the result of every point of a predicted boundary.

    Parameters
    ----------
    study : BoundaryStudy
        The study with its plan.
    results : pathlib.Path
        The folder of its results.

    Returns
    -------
    dict of str to str
        ``pass`` or ``fail`` by the name of the point, and nothing for refused results.
    """
    found = study.score(bundle_at(results))
    return {} if isinstance(found, str) else {one.point.name: one.result for one in found.points}


def standard_results(plan: Path, results: Path) -> dict[str, str | None]:
    """Compute the same errors in binary64 with the standard library.

    Parameters
    ----------
    plan : pathlib.Path
        The plan of a predicted boundary with one channel.
    results : pathlib.Path
        The folder of its results.

    Returns
    -------
    dict of str to str
        ``pass`` or ``fail`` by the name of the point.
    """
    limit = float(json.loads(plan.read_bytes())["channels"][0]["limit"])
    found: dict[str, str | None] = {}
    for point in json.loads((results / "attempts.json").read_bytes())["points"]:
        name = point["name"]
        reference, rollout = (
            [level for level, _ in struct.iter_unpack("<dB", (results / kind / name).read_bytes())]
            for kind in ("reference", "rollout")
        )
        error = math.dist(reference, rollout) / math.sqrt(len(reference))
        found[name] = "pass" if error <= limit else "fail"
    return found


def frame(folder: Path, documents: int) -> tuple[Path, str]:
    """Write a frame with the documents of its plan, the same on every machine.

    Parameters
    ----------
    folder : pathlib.Path
        An empty folder for the files.
    documents : int
        The number of documents that the frame lists.

    Returns
    -------
    tuple of pathlib.Path and str
        The frame and the digest it is pinned by.
    """
    data = canonical_bytes(document(1))
    listed: list[JsonValue] = []
    for index in range(documents):
        name = f"part-{index:03d}.json"
        (folder / name).write_bytes(data)
        listed.append({"name": name, "sha256": hashlib.sha256(data).hexdigest()})
    frozen = canonical_bytes(
        {
            "format": "sealed-frame-1",
            "experiment": "timing",
            "author": "a.writer",
            "documents": listed,
            "network": False,
            "randomness": None,
        }
    )
    (folder / "frame.json").write_bytes(frozen)
    return folder / "frame.json", hashlib.sha256(frozen).hexdigest()


def operations(folder: Path) -> list[Operation]:
    """Return every timed call: both implementations of each operation.

    Parameters
    ----------
    folder : pathlib.Path
        An empty folder for the frames. It must stay while the calls are made.

    Returns
    -------
    list of Operation
        The calls in their fixed order.
    """
    rows: list[Operation] = []
    for records, epochs, recipes, steps in zip(RECORDS, EPOCHS, RECIPES, STEPS, strict=True):
        value = document(records)
        data = canonical_bytes(value)
        place = folder / str(records)
        place.mkdir()
        path, pin = frame(place, records)
        frame_bytes = sum(file.stat().st_size for file in place.iterdir())

        def read(data: bytes = data) -> object:
            return parse_strict(data, max_bytes=MAX_BYTES)

        def read_standard(data: bytes = data) -> object:
            return json.loads(data)

        def write(value: JsonValue = value) -> object:
            return canonical_bytes(value)

        def write_standard(value: JsonValue = value) -> object:
            text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            return text.encode("utf-8")

        def check(path: Path = path, pin: str = pin) -> object:
            return read_frame(path, pin).documents

        def check_standard(path: Path = path) -> object:
            found = [
                (one["name"], one["sha256"], (path.parent / one["name"]).read_bytes())
                for one in json.loads(path.read_bytes())["documents"]
            ]
            return tuple(
                name for name, digest, data in found if hashlib.sha256(data).hexdigest() == digest
            )

        results = cohort(epochs)
        scored = canonical_bytes(results)
        held = place / "results"
        held.mkdir()
        (held / "cohort.json").write_bytes(scored)
        frozen = place / "plan.json"
        frozen.write_bytes(canonical_bytes(frozen_plan(results)))
        study = ImprovementStudy(frozen.read_bytes())
        study_bytes = len(scored) + frozen.stat().st_size

        sealed_in = place / "challenge"
        sealed_in.mkdir()
        three = challenge(sealed_in, recipes)
        three_bytes = sum(file.stat().st_size for file in three)

        def decide(three: tuple[Path, Path, Path] = three) -> object:
            return package_right(*three)

        def decide_standard(three: tuple[Path, Path, Path] = three) -> object:
            return standard_right(*three)

        predicted = place / "boundary"
        predicted.mkdir()
        two = boundary(predicted, steps)
        two_bytes = sum(file.stat().st_size for file in predicted.rglob("*") if file.is_file())
        bounds = BoundaryStudy(two[0].read_bytes())

        def compare(bounds: BoundaryStudy = bounds, results: Path = two[1]) -> object:
            return package_results(bounds, results)

        def compare_standard(two: tuple[Path, Path] = two) -> object:
            return standard_results(*two)

        def means(data: bytes = scored) -> object:
            return package_means(data)

        def means_standard(data: bytes = scored) -> object:
            return standard_means(data)

        def ask(study: ImprovementStudy = study, held: Path = held) -> object:
            return package_states(study, held)

        def ask_standard(frozen: Path = frozen, held: Path = held) -> object:
            return standard_states(frozen, held)

        rows += [
            Operation("read", "package", len(data), read),
            Operation("read", "standard library", len(data), read_standard),
            Operation("write", "package", len(data), write),
            Operation("write", "standard library", len(data), write_standard),
            Operation("check", "package", frame_bytes, check),
            Operation("check", "standard library", frame_bytes, check_standard),
            Operation("score", "package", len(scored), means),
            Operation("score", "standard library", len(scored), means_standard),
            Operation("ask", "package", study_bytes, ask),
            Operation("ask", "standard library", study_bytes, ask_standard),
            Operation("decide", "package", three_bytes, decide),
            Operation("decide", "standard library", three_bytes, decide_standard),
            Operation("compare", "package", two_bytes, compare),
            Operation("compare", "standard library", two_bytes, compare_standard),
        ]
    alone = folder / "step"
    alone.mkdir()
    sealed, digest = frame(alone, 1)
    step_bytes = sum(file.stat().st_size for file in alone.iterdir())

    def start() -> object:
        report = run_step(sealed, digest, PROGRAM, folder=alone, limits=Limits(600, 0))
        return report.code

    def start_standard() -> object:
        return run_child(PROGRAM, cwd=alone, timeout=600, environment={})[0]

    rows += [
        Operation("start", "package", step_bytes, start),
        Operation("start", "standard library", step_bytes, start_standard),
    ]
    return rows


def summary(rounds: Sequence[Sequence[int]]) -> dict[str, object]:
    """Summarise the samples of one operation.

    Parameters
    ----------
    rounds : collections.abc.Sequence of sequences of int
        The nanoseconds of each call, by round; at least two rounds of the same size.

    Returns
    -------
    dict
        The minimum, the median, the 95th and 99th percentiles, the mean and the maximum in
        nanoseconds, the calls per second at the mean, and the median of every round, which shows
        how steady the machine was. The mean carries its standard uncertainty, evaluated from the
        spread of the round means as JCGM 100:2008 describes for a type A evaluation.
    """
    samples = [sample for one in rounds for sample in one]
    cuts = statistics.quantiles(samples, n=100, method="inclusive")
    mean = statistics.fmean(samples)
    uncertainty = statistics.stdev(statistics.fmean(one) for one in rounds) / len(rounds) ** 0.5
    return {
        "minimum_ns": min(samples),
        "p50_ns": round(cuts[49]),
        "p95_ns": round(cuts[94]),
        "p99_ns": round(cuts[98]),
        "mean_ns": round(mean),
        "mean_standard_uncertainty_ns": round(uncertainty, 1),
        "maximum_ns": max(samples),
        "calls_per_second": round(1e9 / mean, 1),
        "round_p50_ns": [round(statistics.median(one)) for one in rounds],
    }


def measure(operation: Operation, *, warm_up: int, samples: int, rounds: int) -> dict[str, object]:
    """Time one operation: discard the first calls of every round, then keep each call's time.

    Parameters
    ----------
    operation : Operation
        The call to time.
    warm_up : int
        Calls at the start of a round that are not kept.
    samples : int
        Calls of a round that are kept.
    rounds : int
        How often the whole is repeated.

    Returns
    -------
    dict
        The operation's identity and its summary.
    """
    kept: list[list[int]] = []
    clock = time.perf_counter_ns
    for _ in range(rounds):
        for _ in range(warm_up):
            operation.call()
        times: list[int] = []
        for _ in range(samples):
            start = clock()
            operation.call()
            times.append(clock() - start)
        kept.append(times)
    return {
        "operation": operation.name,
        "implementation": operation.implementation,
        "document_bytes": operation.document_bytes,
        **summary(kept),
    }


def first_value(path: Path, name: str | None = None) -> str | None:
    """Return the first line of a system file, or the first value of a named field in it.

    Parameters
    ----------
    path : pathlib.Path
        The file, for example ``/proc/cpuinfo``.
    name : str, optional
        The field before the colon; the whole first line when omitted.

    Returns
    -------
    str or None
        The text, or None when this machine has no such file or field.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    if name is None:
        return lines[0] if lines else None
    values = [
        value.strip()
        for key, _, value in (line.partition(":") for line in lines)
        if key.strip() == name
    ]
    return values[0] if values else None


def _git(root: Path, *arguments: str) -> bytes | None:
    """Return what Git answers, or None when it gives no answer."""
    try:
        code, output = run_child(("/usr/bin/git", *arguments), cwd=root, timeout=60)
    except ChildUnavailableError:
        return None
    return output.strip() if code == 0 else None


def revision(root: Path) -> dict[str, object]:
    """Return the measured commit and whether tracked files differ from it.

    Parameters
    ----------
    root : pathlib.Path
        The checkout.

    Returns
    -------
    dict
        ``commit`` and ``modified``; None for what Git does not answer, so both outside a checkout.
    """
    head = _git(root, "rev-parse", "HEAD")
    if head is None:
        return {"commit": None, "modified": None}
    changes = _git(root, "status", "--porcelain", "--untracked-files=no")
    return {"commit": head.decode("ascii"), "modified": None if changes is None else bool(changes)}


def report(command: Sequence[str], *, warm_up: int, samples: int, rounds: int) -> dict[str, object]:
    """Measure every operation and return the complete report.

    Parameters
    ----------
    command : collections.abc.Sequence of str
        The command that asked for the report.
    warm_up : int
        Calls at the start of a round that are not kept.
    samples : int
        Calls of a round that are kept.
    rounds : int
        How often each operation is repeated.

    Returns
    -------
    dict
        The report: its origin, the machine, the settings and one row per operation and
        implementation.
    """
    before = os.getloadavg()
    with tempfile.TemporaryDirectory(prefix="timing-") as folder:
        rows = [
            measure(row, warm_up=warm_up, samples=samples, rounds=rounds)
            for row in operations(Path(folder))
        ]
    return {
        "schema": SCHEMA,
        "command": list(command),
        "package_version": __version__,
        **revision(ROOT),
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": {
            "cpu_model": first_value(CPU_INFORMATION, "model name"),
            "architecture": platform.machine(),
            "platform": platform.platform(),
            "python": f"{platform.python_implementation()} {platform.python_version()}",
            "processors": sorted(os.sched_getaffinity(0)),
            "governor": first_value(GOVERNOR),
            "load_before": list(before),
            "load_after": list(os.getloadavg()),
            "isolated": False,
        },
        "settings": {"warm_up": warm_up, "samples": samples, "rounds": rounds},
        "rows": rows,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Measure and write one report.

    Parameters
    ----------
    argv : collections.abc.Sequence of str, optional
        The arguments; the process arguments when omitted.

    Returns
    -------
    int
        Zero once the report is written. The process ends with 2 for arguments that are refused and
        with 3 for a report that cannot be written.
    """
    parser = argparse.ArgumentParser(
        description="Time the strict JSON functions, the harness and the score."
    )
    parser.add_argument("--output", type=Path, required=True, help="the report to write")
    parser.add_argument("--warm-up", type=int, default=50, help="calls not kept per round")
    parser.add_argument("--samples", type=int, default=400, help="calls kept per round")
    parser.add_argument("--rounds", type=int, default=5, help="repetitions of the whole")
    arguments = list(sys.argv[1:] if argv is None else argv)
    chosen = parser.parse_args(arguments)
    if chosen.warm_up < 0 or min(chosen.samples, chosen.rounds) < 2:
        parser.error("at least two samples, two rounds and no negative count")
    result = report(
        ["benchmarks/measure.py", *arguments],
        warm_up=chosen.warm_up,
        samples=chosen.samples,
        rounds=chosen.rounds,
    )
    try:
        chosen.output.write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    except OSError:
        parser.exit(3, f"{parser.prog}: the report cannot be written\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
