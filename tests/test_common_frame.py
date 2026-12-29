# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — the sealed frame
"""Admit the pinned frame with its plan, and refuse everything else before it is interpreted."""

from __future__ import annotations

import copy
import hashlib
import os
from pathlib import Path
from typing import Any

import pytest

from frame_documents import PLAN, content, seal, write
from probantia_experiments.common.frame import Commitment, SealedFrame, read_frame
from probantia_experiments.common.refusal import HarnessRefusal

DIGEST = hashlib.sha256(PLAN).hexdigest()
COMMITTED = {"commitment_sha256": "5" * 64, "custodian": "a.keeper"}
LIMIT = 16 * 1024 * 1024


def refusal(path: Path, pin: str) -> HarnessRefusal:
    """Return the refusal of a frame, which names no cause of its own."""
    with pytest.raises(HarnessRefusal) as refused:
        read_frame(path, pin)
    assert refused.value.__cause__ is None
    return refused.value


def test_the_pinned_frame_is_read(tmp_path: Path) -> None:
    """Return every declaration of the frame, with and without randomness and a network."""
    path, pin = seal(tmp_path)
    assert read_frame(path, pin) == SealedFrame(
        pin, "tones", "a.writer", ("plan.md",), network=False, commitment=None
    )
    path, pin = seal(tmp_path, network=True, randomness=COMMITTED)
    frame = read_frame(path, pin)
    assert (frame.network, frame.commitment) == (True, Commitment("5" * 64, "a.keeper"))


def test_a_frame_with_one_other_byte_is_refused(tmp_path: Path) -> None:
    """Refuse a frame that differs in white space only, and one that is no JSON at all."""
    path, pin = seal(tmp_path)
    path.write_bytes(path.read_bytes() + b"\n")
    assert refusal(path, pin).code == "frame_not_pinned"
    path.write_bytes(b"\xff")
    assert str(refusal(path, pin)) == (
        "frame_not_pinned: the frame has another digest than the pin"
    )


@pytest.mark.parametrize("change", [str.upper, lambda pin: pin[1:], lambda pin: pin + "\n"])
def test_a_pin_of_another_form_is_refused(tmp_path: Path, change: Any) -> None:
    """Accept only 64 lowercase hexadecimal digits, before any file is looked for."""
    assert refusal(tmp_path / "missing", change("a" * 64)).code == "pin_invalid"


def test_a_changed_plan_is_refused(tmp_path: Path) -> None:
    """Refuse a document of the plan that was edited after the frame was sealed."""
    path, pin = seal(tmp_path)
    (tmp_path / "plan.md").write_bytes(PLAN + b"One more comparison.\n")
    assert str(refusal(path, pin)) == (
        "plan_changed: documents[0] has another digest than the frame lists"
    )
    (tmp_path / "plan.md").unlink()
    assert str(refusal(path, pin)) == "file_not_readable: documents[0] cannot be read"


@pytest.mark.parametrize("custodian", ["a.writer", "A.Writer"])
def test_the_author_cannot_be_the_custodian(tmp_path: Path, custodian: str) -> None:
    """Refuse one name for both, in any letter case."""
    path, pin = seal(tmp_path, randomness=COMMITTED | {"custodian": custodian})
    assert refusal(path, pin).code == "custodian_is_author"


FORMS = [
    ({"format": "sealed-frame-2"}, "format has another form"),
    ({"format": 1}, "format has another form"),
    ({"experiment": ""}, "experiment has another form"),
    ({"experiment": "two words"}, "experiment has another form"),
    ({"author": "x" * 129}, "author has another form"),
    ({"network": 0}, "network must be true or false"),
    ({"network": None}, "network must be true or false"),
    ({"extra": 1}, "the frame must have the members format, experiment, author, documents, "),
    ({"documents": {"name": "plan.md"}}, "documents must list 1 to 256 documents"),
    ({"documents": []}, "documents must list 1 to 256 documents"),
    ({"documents": ["plan.md"]}, "documents[0] must have the members name, sha256"),
    ({"documents": [{"name": "plan.md"}]}, "documents[0] must have the members name, sha256"),
    ({"documents": [{"name": "../plan.md", "sha256": DIGEST}]}, "documents[0].name has another"),
    ({"documents": [{"name": "plan.md", "sha256": "5"}]}, "documents[0].sha256 has another form"),
    ({"documents": [{"name": "plan.md", "sha256": DIGEST}] * 2}, "documents names one document"),
    ({"randomness": {}}, "randomness must have the members commitment_sha256, custodian"),
    ({"randomness": COMMITTED | {"custodian": 1}}, "randomness.custodian has another form"),
    ({"randomness": COMMITTED | {"commitment_sha256": "A" * 64}}, "randomness.commitment_sha256"),
]


@pytest.mark.parametrize(("change", "detail"), FORMS)
def test_a_frame_of_another_form_is_refused(
    tmp_path: Path, change: dict[str, Any], detail: str
) -> None:
    """Refuse a missing, unknown or malformed member even under its own digest."""
    refused = refusal(*write(tmp_path, content() | change))
    assert refused.code == "document_malformed"
    assert refused.detail.startswith(detail)


def test_a_frame_that_is_no_strict_document_is_refused(tmp_path: Path) -> None:
    """Refuse a list, a duplicate member, a fraction and a document above one MiB."""
    assert refusal(*write(tmp_path, [])).code == "document_malformed"
    twice = b'{"network": false, "network": true}'
    for data in (b"", twice, b'{"seconds": 1.5}', b'"' + b"x" * 1024 * 1024 + b'"'):
        refused = refusal(*write(tmp_path, data))
        assert refused.code == "document_not_strict"
        assert refused.detail.startswith("the frame: ")


def test_the_number_of_documents_is_bounded(tmp_path: Path) -> None:
    """Admit 256 documents, each checked, and refuse one more."""
    listed = [{"name": f"part-{number}.md", "sha256": DIGEST} for number in range(257)]
    for entry in listed:
        (tmp_path / entry["name"]).write_bytes(PLAN)
    path, pin = seal(tmp_path, documents=listed[:256])
    assert len(read_frame(path, pin).documents) == 256
    assert refusal(*seal(tmp_path, documents=listed)).code == "document_malformed"
    (tmp_path / "part-255.md").write_bytes(b"")
    path, pin = seal(tmp_path, documents=listed[:256])
    assert refusal(path, pin).detail.startswith("documents[255] ")


def test_only_a_regular_file_is_read(tmp_path: Path) -> None:
    """Refuse a link, a folder, a pipe, a device and a name that no file can have, and wait for none."""
    path, pin = seal(tmp_path)
    (tmp_path / "link").symlink_to(path)
    os.mkfifo(tmp_path / "pipe")
    assert refusal(tmp_path / "link", pin).detail == "the frame cannot be read"
    assert refusal(tmp_path / "null\0", pin).detail == "the frame cannot be read"
    for other in (tmp_path, tmp_path / "pipe", Path("/dev/zero")):
        refused = refusal(other, pin)
        assert (refused.code, refused.detail) == (
            "file_not_readable",
            "the frame is no regular file",
        )


def test_a_file_is_read_up_to_its_limit(tmp_path: Path) -> None:
    """Read 16 MiB of a plan and refuse one more byte, without leaving a file open."""
    before = len(os.listdir("/proc/self/fd"))
    data = bytes(LIMIT)
    (tmp_path / "large").write_bytes(data)
    listed = [{"name": "large", "sha256": hashlib.sha256(data).hexdigest()}]
    path, pin = seal(tmp_path, documents=listed)
    assert read_frame(path, pin).documents == ("large",)
    with (tmp_path / "large").open("ab") as stream:
        stream.write(b"\0")
    assert str(refusal(path, pin)) == "file_not_readable: documents[0] is larger than 16 MiB"
    assert len(os.listdir("/proc/self/fd")) == before


def test_a_refusal_keeps_its_parts() -> None:
    """Keep the code and the detail when it is rebuilt, as for another process."""
    refused = copy.deepcopy(HarnessRefusal("plan_changed", "documents[0]"))
    assert (refused.code, refused.detail, refused.args) == (
        "plan_changed",
        "documents[0]",
        ("plan_changed", "documents[0]"),
    )
    assert str(refused) == "plan_changed: documents[0]"
