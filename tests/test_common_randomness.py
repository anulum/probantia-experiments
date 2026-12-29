# SPDX-License-Identifier: AGPL-3.0-or-later
# Commercial license available
# © Concepts 1996–2026 Miroslav Šotek. All rights reserved.
# © Code 2020–2026 Miroslav Šotek. All rights reserved.
# ORCID: 0009-0009-3560-0851
# Contact: www.anulum.li | protoscience@anulum.li
# PROBANTIA-EXPERIMENTS — random numbers of a released secret
"""Hold the streams to written vectors, to an independent derivation and to their laws."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.configuration import set_hypothesis_home_dir

from frame_documents import seal
from probantia_experiments.common.frame import SealedFrame, read_frame
from probantia_experiments.common.randomness import (
    Randomness,
    Stream,
    commitment_sha256,
    open_release,
)
from probantia_experiments.common.refusal import HarnessRefusal

set_hypothesis_home_dir(Path(__file__).resolve().parents[1] / ".tool-cache/hypothesis")
PROFILE = settings(database=None, deadline=None, max_examples=200)
SECRET = bytes(range(32))
FRAME = "ab" * 32
NAMES = st.from_regex(r"[A-Za-z0-9][A-Za-z0-9._/@:-]{0,127}", fullmatch=True)
SECRETS = st.binary(min_size=32, max_size=32)


def order() -> Stream:
    """Return the stream of the written vectors from its beginning."""
    return Randomness(FRAME, SECRET).stream("order")


def sha256(data: bytes) -> bytes:
    """Return the digest of some bytes."""
    return hashlib.sha256(data).digest()


def keyed(key: bytes, message: bytes) -> bytes:
    """Compute HMAC-SHA256 from its definition, without the module that the package uses."""
    padded = key.ljust(64, b"\0")
    inner = sha256(bytes(byte ^ 0x36 for byte in padded) + message)
    return sha256(bytes(byte ^ 0x5C for byte in padded) + inner)


def test_the_written_vectors_hold() -> None:
    """Agree with the numbers of the documentation, which another program computed."""
    assert commitment_sha256("tones", "a.keeper", SECRET) == (
        "c3117a4aef7d10c7f7542cbd3df873e68c0efe9358a3036ec17eba9d2a327015"
    )
    stream = order()
    assert [stream.block().hex() for _ in range(3)] == [
        "71f774bf516bb3f6b294ee2c7166aca924e194ae5edc9bc83b4f2008b47b0a22",
        "5dcf3caf0f65062efb37e5a9069608f560573d761d84611962f660af7418b30d",
        "9c452077a175051873b5d7256e08d96df9d4958f5fb590134f2698e336638b8f",
    ]


@PROFILE
@given(SECRETS, SECRETS, NAMES, st.integers(1, 1 << 256))
def test_a_stream_follows_its_definition(
    secret: bytes, frame: bytes, name: str, bound: int
) -> None:
    """Derive the same numbers from the definition alone."""
    key = keyed(secret, b"probantia-experiments stream 1\0" + frame + name.encode())
    blocks = [keyed(key, number.to_bytes(8, "big")) for number in range(40)]
    values = [int.from_bytes(block, "big") for block in blocks]
    stream = Randomness(frame.hex(), secret).stream(name)
    assert [stream.block() for _ in range(3)] == blocks[:3]
    assert stream.fraction() == (values[3] >> 203) / 2**53
    accepted = [value for value in values[4:] if value < (1 << 256) // bound * bound]
    # 36 blocks in a row above the largest multiple are less likely than 1 in 60 000 million.
    assert stream.below(bound) == accepted[0] % bound


def test_a_block_that_would_favour_small_numbers_is_passed_over() -> None:
    """Pass over a block equal to the largest multiple of the bound, and take one below it."""
    stream = Stream(bytes(32))
    first, second = (int.from_bytes(stream.block()) for _ in range(2))
    assert first >= 1 << 255 and second < first
    assert Stream(bytes(32)).below(first + 1) == first
    assert Stream(bytes(32)).below(first) == second


@pytest.mark.parametrize("bound", [0, -1, (1 << 256) + 1])
def test_a_bound_outside_its_range_is_refused(bound: int) -> None:
    """Accept 1 to 2 to the power of 256, and draw nothing for another bound."""
    stream = order()
    with pytest.raises(HarnessRefusal, match="bound_invalid"):
        stream.below(bound)
    assert stream.block() == order().block()
    assert order().below(1) == 0
    assert order().below(1 << 256) == int.from_bytes(order().block())


@PROFILE
@given(SECRETS, st.lists(st.integers(), max_size=30))
def test_a_shuffle_keeps_every_item(secret: bytes, items: list[int]) -> None:
    """Return the same items, as the described exchange of places orders them."""
    given_items = list(items)
    shuffled = Stream(secret).shuffled(items)
    assert Counter(shuffled) == Counter(items)
    assert items == given_items
    draws, expected = Stream(secret), list(items)
    for last in reversed(range(1, len(items))):
        other = draws.below(last + 1)
        expected[last], expected[other] = expected[other], expected[last]
    assert shuffled == expected


def test_every_order_is_equally_likely() -> None:
    """Find each of the 24 orders of four items about as often as the others."""
    stream = order()
    found = Counter("".join(stream.shuffled("abcd")) for _ in range(24_000))
    assert len(found) == 24
    # The statistic of 23 degrees of freedom is above 49.7 once in a thousand secrets.
    assert sum((count - 1000) ** 2 / 1000 for count in found.values()) < 49.7


@PROFILE
@given(SECRETS, st.integers(1, 50), st.lists(st.booleans(), max_size=20))
def test_a_stream_does_not_depend_on_another(secret: bytes, bound: int, turns: list[bool]) -> None:
    """Draw the same numbers whatever another stream of the same secret draws in between."""
    apart, mixed = Randomness(FRAME, secret), Randomness(FRAME, secret)
    alone = apart.stream("noise")
    expected = [alone.below(bound) for _ in range(turns.count(True))]
    noise, other = mixed.stream("noise"), mixed.stream("order")
    drawn = [(noise if turn else other).below(bound) for turn in turns]
    assert [value for value, turn in zip(drawn, turns, strict=True) if turn] == expected


def test_a_stream_is_given_out_once() -> None:
    """Refuse the same name again and a name of another form, and separate names and frames."""
    randomness = Randomness(FRAME, SECRET)
    firsts = {randomness.stream(name).block() for name in ("order", "Order", "order/1")}
    firsts.add(Randomness("cd" * 32, SECRET).stream("order").block())
    assert len(firsts) == 4
    with pytest.raises(HarnessRefusal, match="stream_already_taken"):
        randomness.stream("order")
    for name in ("", "two words", "é", "x" * 129, "order\n"):
        with pytest.raises(HarnessRefusal, match="name_invalid"):
            randomness.stream(name)


def committed(folder: Path, **changes: str) -> SealedFrame:
    """Seal a frame with the commitment to the written secret."""
    commitment = {
        "commitment_sha256": commitment_sha256("tones", "a.keeper", SECRET),
        "custodian": "a.keeper",
    }
    return read_frame(*seal(folder, randomness=commitment | changes))


def released(folder: Path, frame: SealedFrame, **changes: Any) -> Path:
    """Write a release for a frame, with some members changed."""
    release = {
        "format": "secret-release-1",
        "frame_sha256": frame.sha256,
        "secret": SECRET.hex(),
    }
    (folder / "release.json").write_text(json.dumps(release | changes))
    return folder / "release.json"


def test_a_release_opens_under_its_frame(tmp_path: Path) -> None:
    """Give the streams of the secret under the digest of the frame."""
    frame = committed(tmp_path)
    stream = open_release(released(tmp_path, frame), frame).stream("order")
    assert stream.block() == Randomness(frame.sha256, SECRET).stream("order").block()


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"frame_sha256": FRAME}, "release_for_another_frame"),
        ({"secret": "00" * 32}, "secret_not_committed"),
        ({"format": "secret-release-2"}, "document_malformed"),
        ({"secret": "00"}, "document_malformed"),
        ({"note": ""}, "document_malformed"),
    ],
)
def test_a_release_that_does_not_fit_is_refused(
    tmp_path: Path, changes: dict[str, Any], code: str
) -> None:
    """Refuse a release for another frame, another secret and another form."""
    frame = committed(tmp_path)
    with pytest.raises(HarnessRefusal, match=code):
        open_release(released(tmp_path, frame, **changes), frame)


def test_a_secret_is_bound_to_its_custodian(tmp_path: Path) -> None:
    """Refuse the right secret when the frame names somebody else as its custodian."""
    frame = committed(tmp_path, custodian="another.keeper")
    with pytest.raises(HarnessRefusal, match="secret_not_committed"):
        open_release(released(tmp_path, frame), frame)


def test_a_frame_without_randomness_opens_no_release(tmp_path: Path) -> None:
    """Refuse every release under a frame that declares no randomness."""
    frame = read_frame(*seal(tmp_path))
    with pytest.raises(HarnessRefusal, match="randomness_not_declared"):
        open_release(released(tmp_path, frame), frame)
