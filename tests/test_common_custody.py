# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — custody of a secret
"""Commit and release real secrets, end the custodian between the steps and count the releases."""

from __future__ import annotations

import json
import os
import shutil
import signal
import tempfile
from pathlib import Path
from typing import Any

import pytest
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    rule,
    run_state_machine_as_test,
)

from frame_documents import seal
from harness_process import answer, measure_children, start
from probantia_experiments.common.custody import commit_secret, release_secret
from probantia_experiments.common.frame import Commitment, read_frame
from probantia_experiments.common.harness import Limits, run_step
from probantia_experiments.common.randomness import commitment_sha256, open_release
from probantia_experiments.common.refusal import HarnessRefusal

# Hypothesis keeps its character tables in a directory; the ignored tool cache holds it, not the public tree.
set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")


@pytest.fixture(autouse=True)
def _measured(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in measure_children(tmp_path_factory.mktemp("coverage")).items():
        monkeypatch.setenv(name, value)


def bound(commitment: Commitment, **changes: str) -> dict[str, str]:
    """Return a commitment as the author writes it into a frame."""
    entry = {"commitment_sha256": commitment.sha256, "custodian": commitment.custodian}
    return entry | changes


def refused_release(folder: Path, frame: Path, pin: str) -> str:
    """Return the code with which a release is refused."""
    with pytest.raises(HarnessRefusal) as refused:
        release_secret(folder, frame, pin)
    assert refused.value.__cause__ is None
    return refused.value.code


def test_a_secret_goes_from_the_custodian_to_the_step(tmp_path: Path) -> None:
    """Commit, seal, release and run; the step and the harness open the same release."""
    custody = tmp_path / "custody"
    commitment = commit_secret(custody, "tones", "a.keeper")
    frame, pin = seal(tmp_path, randomness=bound(commitment))
    release = release_secret(custody, frame, pin)
    assert release == custody / "release.json"
    assert json.loads(release.read_text()).keys() == {"format", "frame_sha256", "secret"}
    assert open_release(release, read_frame(frame, pin)).stream("order").below(6) in range(6)
    report = run_step(
        frame, pin, ["/bin/true"], folder=tmp_path, limits=Limits(120, 0), release=release
    )
    assert (report.ending, report.code) == ("exited", 0)


def test_only_the_custodian_can_open_the_folder(tmp_path: Path) -> None:
    """Write the folder and its files for the owner alone, and leave nothing else behind."""
    before = os.umask(0)
    try:
        commitment = commit_secret(tmp_path / "custody", "tones", "a.keeper")
        release_secret(tmp_path / "custody", *seal(tmp_path, randomness=bound(commitment)))
    finally:
        os.umask(before)
    assert (tmp_path / "custody").stat().st_mode & 0o777 == 0o700
    files = {entry.name: entry.stat().st_mode & 0o777 for entry in (tmp_path / "custody").iterdir()}
    assert files == {"secret.json": 0o600, "release.json": 0o600}


def test_every_secret_is_new(tmp_path: Path) -> None:
    """Draw another secret for each folder and never write into a folder that exists."""
    first = commit_secret(tmp_path / "one", "tones", "a.keeper")
    kept = (tmp_path / "one/secret.json").read_bytes()
    assert commit_secret(tmp_path / "two", "tones", "a.keeper") != first
    with pytest.raises(HarnessRefusal, match="already_committed"):
        commit_secret(tmp_path / "one", "tones", "a.keeper")
    assert (tmp_path / "one/secret.json").read_bytes() == kept


@pytest.mark.parametrize(
    ("folder", "experiment", "custodian", "code"),
    [
        ("custody", "two words", "a.keeper", "name_invalid"),
        ("custody", "tones", "", "name_invalid"),
        ("missing/custody", "tones", "a.keeper", "custody_not_usable"),
        ("a\0b", "tones", "a.keeper", "custody_not_usable"),
    ],
)
def test_a_secret_that_cannot_be_kept_is_refused(
    tmp_path: Path, folder: str, experiment: str, custodian: str, code: str
) -> None:
    """Publish no commitment for a name of another form or a folder that cannot be made."""
    with pytest.raises(HarnessRefusal, match=code):
        commit_secret(tmp_path / folder, experiment, custodian)
    assert list(tmp_path.iterdir()) == []


def test_a_secret_is_released_once(tmp_path: Path) -> None:
    """Refuse a second release for the same frame and for one that was changed afterwards."""
    custody = tmp_path / "custody"
    randomness = bound(commit_secret(custody, "tones", "a.keeper"))
    first = seal(tmp_path, "first.json", randomness=randomness)
    second = seal(tmp_path, "second.json", randomness=randomness, network=True)
    assert refused_release(custody, second[0], first[1]) == "frame_not_pinned"
    release = release_secret(custody, *first)
    kept = release.read_bytes()
    assert refused_release(custody, *first) == "already_released"
    assert refused_release(custody, *second) == "already_released"
    assert release.read_bytes() == kept
    with pytest.raises(HarnessRefusal, match="release_for_another_frame"):
        open_release(release, read_frame(*second))


def test_a_commitment_after_the_seal_is_refused(tmp_path: Path) -> None:
    """Release nothing for a frame that was sealed before the secret was committed."""
    earlier = seal(tmp_path, "earlier.json", randomness=bound(Commitment("5" * 64, "a.keeper")))
    none = seal(tmp_path, "none.json")
    custody = tmp_path / "custody"
    commit_secret(custody, "tones", "a.keeper")
    assert refused_release(custody, *earlier) == "commitment_not_in_frame"
    assert refused_release(custody, *none) == "randomness_not_declared"
    assert not (custody / "release.json").exists()


def test_a_commitment_holds_for_one_experiment_and_custodian(tmp_path: Path) -> None:
    """Refuse the commitment under another experiment, another custodian and the author."""
    custody = tmp_path / "custody"
    commitment = commit_secret(custody, "tones", "a.keeper")
    usual, other = bound(commitment), bound(commitment, custodian="b.keeper")
    for frame, code in (
        (seal(tmp_path, "1", randomness=usual, experiment="chords"), "commitment_not_in_frame"),
        (seal(tmp_path, "2", randomness=other), "commitment_not_in_frame"),
        (seal(tmp_path, "3", randomness=usual, author="A.Keeper"), "custodian_is_author"),
    ):
        assert refused_release(custody, *frame) == code
    assert not (custody / "release.json").exists()


def test_a_folder_that_others_can_open_is_refused(tmp_path: Path) -> None:
    """Refuse a folder with rights for others, one of another owner, and one without a secret."""
    custody = tmp_path / "custody"
    frame = seal(tmp_path, randomness=bound(commit_secret(custody, "tones", "a.keeper")))
    for mode in (0o710, 0o701):
        custody.chmod(mode)
        assert refused_release(custody, *frame) == "custody_not_usable"
    custody.chmod(0o500)
    assert refused_release(custody, *frame) == "custody_not_usable"
    custody.chmod(0o700)
    assert refused_release(Path("/root"), *frame) == "custody_not_usable"
    assert refused_release(tmp_path / "missing", *frame) == "custody_not_usable"
    assert refused_release(tmp_path / "a\0b", *frame) == "custody_not_usable"
    (tmp_path / "empty").mkdir(mode=0o700)
    assert refused_release(tmp_path / "empty", *frame) == "file_not_readable"
    assert release_secret(custody, *frame).exists()


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"format": "committed-secret-2"}, "document_malformed"),
        ({"secret": "00"}, "document_malformed"),
        ({"experiment": 1}, "document_malformed"),
        ({"custodian": None}, "document_malformed"),
        ({"note": ""}, "document_malformed"),
        ({"secret": "00" * 32}, "commitment_not_in_frame"),
    ],
)
def test_a_changed_record_is_refused(tmp_path: Path, changes: dict[str, Any], code: str) -> None:
    """Refuse a record that was edited after the commitment."""
    custody = tmp_path / "custody"
    frame = seal(tmp_path, randomness=bound(commit_secret(custody, "tones", "a.keeper")))
    record = json.loads((custody / "secret.json").read_text())
    (custody / "secret.json").write_text(json.dumps(record | changes))
    assert refused_release(custody, *frame) == code


def test_a_custodian_that_ends_while_committing_publishes_nothing(tmp_path: Path) -> None:
    """End the process before the secret is on the disk: no commitment is known to anybody."""
    custody = tmp_path / "custody"
    status, printed = answer("ends-at-fsync", "commit", custody, "tones", "a.keeper")
    assert (status, printed) == (-signal.SIGSYS, "")
    assert custody.is_dir()
    with pytest.raises(HarnessRefusal, match="already_committed"):
        commit_secret(custody, "tones", "a.keeper")


@pytest.mark.parametrize(
    ("kernel", "released"),
    [("ends-at-fsync", False), ("ends-at-link", False), ("ends-at-unlink", True)],
)
def test_a_custodian_that_ends_while_releasing_never_releases_twice(
    tmp_path: Path, kernel: str, released: bool
) -> None:
    """End the process at each step of a release: afterwards there is a whole one or none."""
    custody = tmp_path / "custody"
    randomness = bound(commit_secret(custody, "tones", "a.keeper"))
    first = seal(tmp_path, "first.json", randomness=randomness)
    second = seal(tmp_path, "second.json", randomness=randomness, network=True)
    status, printed = answer(kernel, "release", custody, *first)
    assert (status, printed) == (-signal.SIGSYS, "")
    release = custody / "release.json"
    assert release.exists() is released
    if released:
        assert open_release(release, read_frame(*first))
        assert refused_release(custody, *second) == "already_released"
    else:
        assert open_release(release_secret(custody, *second), read_frame(*second))
    assert refused_release(custody, *first) == "already_released"
    [left] = custody.glob("unfinished-*")
    assert left.stat().st_mode & 0o777 == 0o600


def test_custodians_at_the_same_time_commit_once(tmp_path: Path) -> None:
    """Let six processes commit a secret in one folder at once; one of them succeeds, and its secret is kept."""
    custody = tmp_path / "custody"
    processes = [start("usual", "commit", custody, "tones", "a.keeper") for _ in range(6)]
    printed = [process.communicate(timeout=600)[0].strip() for process in processes]
    assert sorted(printed) == ["already_committed"] * 5 + ["committed"]
    secret = bytes.fromhex(json.loads((custody / "secret.json").read_text())["secret"])
    commitment = Commitment(commitment_sha256("tones", "a.keeper", secret), "a.keeper")
    frame = seal(tmp_path, randomness=bound(commitment))
    assert open_release(release_secret(custody, *frame), read_frame(*frame))


def test_custodians_at_the_same_time_release_once(tmp_path: Path) -> None:
    """Let six processes release the secret for six frames at once; one of them succeeds."""
    custody = tmp_path / "custody"
    randomness = bound(commit_secret(custody, "tones", "a.keeper"))
    documents = [
        seal(tmp_path, f"{number}.json", randomness=randomness, author=f"writer-{number}")
        for number in range(6)
    ]
    processes = [start("usual", "release", custody, *frame) for frame in documents]
    printed = [process.communicate(timeout=600)[0].strip() for process in processes]
    assert sorted(printed) == ["already_released"] * 5 + ["released"]
    winner = documents[printed.index("released")]
    assert open_release(custody / "release.json", read_frame(*winner))


class Custody(RuleBasedStateMachine):
    """Commit, seal and release in any order and compare with a model of what was released."""

    def __init__(self) -> None:
        super().__init__()
        self.folder = Path(tempfile.mkdtemp())
        self.commitments: list[Commitment] = []
        self.frames: list[tuple[Path, str, int | None]] = []
        self.released: dict[int, str] = {}

    def teardown(self) -> None:
        """Remove the files of this example."""
        shutil.rmtree(self.folder)

    @initialize()
    def begin(self) -> None:
        """Start with one secret and one frame that is sealed with it."""
        self.add_secret()
        self.add_frame(0, network=False)

    def add_secret(self) -> None:
        """Commit a secret in a folder of its own."""
        folder = self.folder / f"custody-{len(self.commitments)}"
        self.commitments.append(commit_secret(folder, "tones", "a.keeper"))

    def add_frame(self, which: int, *, network: bool) -> None:
        """Seal a frame with a commitment that exists, or without randomness."""
        known = which < len(self.commitments)
        randomness = bound(self.commitments[which]) if known else None
        name = f"frame-{len(self.frames)}.json"
        path, pin = seal(self.folder, name, randomness=randomness, network=network)
        self.frames.append((path, pin, which if known else None))

    @rule()
    def commit(self) -> None:
        """Keep one more secret."""
        self.add_secret()

    @rule(which=st.integers(0, 3), network=st.booleans())
    def seal(self, which: int, network: bool) -> None:
        """Seal one more frame."""
        self.add_frame(which, network=network)

    @rule(custody=st.integers(0, 3), frame=st.integers(0, 5))
    def release(self, custody: int, frame: int) -> None:
        """Ask one custodian for a release for one of the frames."""
        path, pin, sealed_with = self.frames[frame % len(self.frames)]
        custody %= len(self.commitments)
        folder = self.folder / f"custody-{custody}"
        if sealed_with == custody and custody not in self.released:
            assert open_release(release_secret(folder, path, pin), read_frame(path, pin))
            self.released[custody] = pin
        else:
            reasons = {None: "randomness_not_declared", custody: "already_released"}
            reason = reasons.get(sealed_with, "commitment_not_in_frame")
            assert refused_release(folder, path, pin) == reason

    @invariant()
    def one_release_each(self) -> None:
        """Find exactly the releases of the model on the disk, each for its first digest."""
        found = {
            int(path.parent.name.removeprefix("custody-")): json.loads(path.read_text())
            for path in self.folder.glob("custody-*/release.json")
        }
        assert {number: entry["frame_sha256"] for number, entry in found.items()} == self.released


def test_custodians_in_any_order() -> None:
    """Follow one order that meets every answer, then orders drawn at random."""
    known = Custody()
    known.begin()
    known.commit()
    known.seal(which=3, network=False)
    for custody, frame in ((0, 0), (0, 0), (1, 0), (0, 1)):
        known.release(custody=custody, frame=frame)
        known.one_release_each()
    known.teardown()
    # The class that the library makes for this names the library's file, not this one, as the place of the test.
    drawn = settings(database=None, deadline=None, max_examples=10, stateful_step_count=15)
    run_state_machine_as_test(Custody, settings=drawn)
