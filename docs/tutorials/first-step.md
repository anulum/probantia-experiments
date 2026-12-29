<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — tutorial of a first step
-->

# Run a first step under a frozen frame

This page takes ten minutes. It plans a small experiment with a random order, seals the plan, releases the randomness and runs one step. It then shows what the harness refuses. It needs Linux and the package, installed as the [first tutorial](first-report.md) says. The checks run every example on this page and compare its output.

## Commit the randomness

Two people take part. The author plans the experiment. The custodian keeps a secret from which the random numbers will come, and publishes only a commitment to it.

```pycon
>>> import hashlib, json, sys, tempfile
>>> from pathlib import Path
>>> from probantia_experiments.common.custody import commit_secret, release_secret
>>> folder = Path(tempfile.mkdtemp())
>>> commitment = commit_secret(folder / "custody", experiment="tones", custodian="mira")
>>> len(commitment.sha256)
64

```

## Seal the frame

The author writes the plan and the frame. The frame lists the plan with its digest, declares no network and holds the commitment. Its own digest is the pin of the experiment.

```pycon
>>> plan = folder / "plan.md"
>>> _ = plan.write_text("Play the tones a, b and c in a random order.\n")
>>> frame = folder / "frame.json"
>>> _ = frame.write_text(
...     json.dumps(
...         {
...             "format": "sealed-frame-1",
...             "experiment": "tones",
...             "author": "jonas",
...             "documents": [
...                 {"name": "plan.md", "sha256": hashlib.sha256(plan.read_bytes()).hexdigest()},
...             ],
...             "network": False,
...             "randomness": {
...                 "commitment_sha256": commitment.sha256,
...                 "custodian": commitment.custodian,
...             },
...         }
...     )
... )
>>> pin = hashlib.sha256(frame.read_bytes()).hexdigest()

```

## Release the randomness and run

The frame is final, so the custodian releases the secret for its digest. The order comes from a stream with a name of its own.

```pycon
>>> from probantia_experiments.common.frame import read_frame
>>> from probantia_experiments.common.randomness import open_release
>>> release = release_secret(folder / "custody", frame, pin)
>>> order = open_release(release, read_frame(frame, pin)).stream("order").shuffled("abc")
>>> sorted(order)
['a', 'b', 'c']

```

The step is a program with bounds for its time and its output. This one prints the order and tries to open a connection.

```pycon
>>> from probantia_experiments.common.harness import Limits, run_step
>>> program = """
... import socket, sys
... print("played", len(sys.argv[1:]))
... try:
...     socket.create_connection(("127.0.0.1", 80))
... except PermissionError:
...     print("no network")
... """
>>> def play():
...     return run_step(
...         frame,
...         pin,
...         [sys.executable, "-c", program, *order],
...         folder=folder,
...         limits=Limits(seconds=600, output_bytes=10_000),
...         release=release,
...     )
>>> report = play()
>>> report.ending, report.code
('exited', 0)
>>> report.stdout.decode().splitlines()
['played 3', 'no network']

```

A step that is written in Python can also open the release itself and take its streams there.

## See what is refused

The secret is released once. A second request is refused, for this frame and for any other.

```pycon
>>> from probantia_experiments.common.refusal import HarnessRefusal
>>> try:
...     release_secret(folder / "custody", frame, pin)
... except HarnessRefusal as refusal:
...     print(refusal)
already_released: a secret is released once

```

A plan that changes after the seal stops the experiment before anything runs.

```pycon
>>> _ = plan.write_text("Play the tones a, b and d in a random order.\n")
>>> try:
...     play()
... except HarnessRefusal as refusal:
...     print(refusal)
plan_changed: documents[0] has another digest than the frame lists

```

Remove the files of this page when you are done.

```pycon
>>> import shutil
>>> shutil.rmtree(folder)

```

The [harness reference](../api/harness.md) lists every refusal, and what the isolation of a step does not cover.
