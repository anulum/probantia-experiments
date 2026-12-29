<!--
SPDX-License-Identifier: AGPL-3.0-or-later
Commercial license available
© Concepts 1996–2026 Miroslav Šotek. All rights reserved.
© Code 2020–2026 Miroslav Šotek. All rights reserved.
ORCID: 0009-0009-3560-0851
Contact: www.anulum.li | protoscience@anulum.li
PROBANTIA-EXPERIMENTS — harness reference
-->

# Experiment harness

An experiment is planned before it runs. The harness holds every step of it to that plan: it runs only under the frame that the experiment was written for, has no network unless the frame declares one, and takes its random numbers from a secret that was committed before the frame was sealed. The [tutorial](../tutorials/first-step.md) runs a first step.

The harness is a set of Python functions. It needs Linux on x86-64 or 64-bit ARM and has no command of its own yet. A program that launches runs can find and call it [by its name](#under-a-launcher).

## The frame

A frame is one strict JSON document of at most one MiB with exactly these members:

| Member | Content |
| --- | --- |
| `format` | `sealed-frame-1` |
| `experiment` | The name of the experiment |
| `author` | Who wrote the frame |
| `documents` | 1 to 256 documents of the plan, each with its `name` and `sha256`; they lie beside the frame |
| `network` | `true` when the steps may use the network of the machine, otherwise `false` |
| `randomness` | `null`, or the `commitment_sha256` to a secret and its `custodian` |

A name of an experiment or a person has 1 to 128 letters, digits and the characters `._/@:-`, and begins with a letter or a digit.

The SHA-256 of the frame's bytes is its identity. An experiment records it as its pin. The harness computes it from the bytes it is about to read and refuses any other frame before it interprets anything. It then computes the digest of every listed document, so a plan that was edited after the seal is refused as well.

`network` is all or nothing. A step with a declared network has the network of the machine; the harness does not limit which addresses it uses.

## The isolation of a step

A step is one program with its arguments, started without a shell.

**The network.** The kernel gives the step a network namespace of its own, whose only interface is down. Before the isolation, the harness opens a listener on the loopback address and connects to it. The same connection must fail afterwards for the one reason that no network is there. The step is then refused every new socket by a filter of system calls that neither it nor its descendants can remove. That closes the way to sockets in the file system, which a network namespace leaves open. When one of these measures cannot be taken or proved, the step does not start.

**The processes.** The step has a process namespace of its own. When it ends, reaches a bound, or its harness is interrupted or killed, the kernel ends every process that it started, also one that moved to another session.

**The start.** The step sees the variables that the caller names and no others, reads nothing from its standard input, inherits no open file and cannot gain privileges.

**The bounds.** The caller sets the time and the size of both outputs together. A step that reaches a bound is ended and reported as `time_limit` or `output_limit`.

### What is not isolated

- **Files.** The step runs as the same user. It can read and change what this user can, and it can exchange data with a process outside through a file, a named pipe or a network file system that is mounted. The harness checks the frame and the plan before the step starts, not again while it runs.
- **Memory, processor time and disk space.** Only the time that passes and the output are bounded.
- **Other randomness.** The step can still read the clock and the random numbers of the operating system. The harness cannot tell whether it used them.
- **A declared network.** With it, the filter and the network namespace are absent. A program outside that is reached through it can act for the step after its end.

Without a declared network, a program that needs a socket for itself does not run. In Python these are the managers of `multiprocessing` and its start method `forkserver`, which is the usual one from Python 3.14; `spawn` and `fork` work. Inside the step the user appears as `nobody`, and files that it writes belong to the usual user.

### Where it runs

The harness needs no privileges. It needs a kernel that lets a user create namespaces. Ubuntu 24.04 restricts them, and the harness works within that restriction. The default settings of Docker refuse them, so inside such a container every step is refused with `isolation_not_available`, also a step whose frame declares a network.

### When somebody interferes

The harness tells the isolating processes to end by closing a pipe and waits until every process of the step is gone. When they do not follow within five seconds, for example because they were stopped from outside, it kills them. Only then, and when they are killed from outside, the call can return a moment before the last process has ended.

## Under a launcher

A launcher keeps the record of a run: what was planned, what was started and how it ended. It does not need to know this package. The package names its harness in its metadata, as the entry point `isolated-step` of the group `probantia.harnesses`. When Probantia launches a run whose order names that harness, it calls `probantia_experiments.common.launch.start` with plain values: the frame and its digest, the command, the working folder, both bounds, the variables and the release.

`start` runs the program with `run_step`, so everything on this page holds. It differs in one answer. When the isolating process was ended from outside, a program was already running and nobody saw its end. `run_step` refuses that with `isolation_lost`. `start` returns the ending `unobserved`, without the output, so that the launcher records an incomplete run. Every other refusal says that nothing was started, and the launcher keeps its code and its sentence.

The launcher may allow a longer time or a larger output than this harness does. `start` then refuses with `limits_invalid`.

## Randomness

1. **Commit.** The custodian calls `commit_secret`. The secret comes from the operating system and stays in a folder that only this user can open. The commitment goes to the author.
2. **Seal.** The author writes the commitment and the name of the custodian into the frame. The author cannot be the custodian.
3. **Release.** When the frame is final, the custodian calls `release_secret` with its digest. This is possible once. A frame that was sealed without this commitment gets nothing.
4. **Run.** `run_step` refuses a frame with randomness until the release is given, and checks the release against the frame. `open_release` gives the streams of random numbers.

A release appears complete, under its final name, and never replaces another. After a crash there is either no `release.json`, and the secret can still be released once, or a complete one, and it cannot.

**What this does not show.** The harness compares names; it cannot tell whether two names belong to two people. The custodian is trusted not to look at the secret, not to pass it on early and not to delete the record of a release. A release is not signed.

### The derivation

Any program can repeat the derivation. `||` joins bytes, names are ASCII, and `\0` is a null byte.

```text
commitment = SHA-256("probantia-experiments commitment 1\0"
                     || experiment || "\0" || custodian || "\0" || secret)
key(name)  = HMAC-SHA256(secret, "probantia-experiments stream 1\0"
                     || the 32 bytes of the frame's digest || name)
block(i)   = HMAC-SHA256(key(name), i as 8 bytes, most significant first)
```

A stream begins with block 0, and every number takes whole blocks:

- `below(n)` reads a block as a number, most significant byte first. It passes over a block that is not below the largest multiple of `n` up to 2 to the power of 256. The answer is the remainder of the first other block.
- `fraction()` is the first 53 bits of a block, divided by 2 to the power of 53.
- `shuffled(items)` goes from the last place down to the second and exchanges the item there with the one at `below` of the number of places left, counted from 0.

For the secret `000102…1f` (the bytes 0 to 31), the experiment `tones`, the custodian `a.keeper` and a frame whose digest is `ab` 32 times:

| Value | Hexadecimal |
| --- | --- |
| commitment | `c3117a4aef7d10c7f7542cbd3df873e68c0efe9358a3036ec17eba9d2a327015` |
| key of the stream `order` | `f04eefce66b8c725f6654be7f1da05c025ac8f964afeea64221f70d01f641d6d` |
| block 0 | `71f774bf516bb3f6b294ee2c7166aca924e194ae5edc9bc83b4f2008b47b0a22` |
| block 1 | `5dcf3caf0f65062efb37e5a9069608f560573d761d84611962f660af7418b30d` |
| block 2 | `9c452077a175051873b5d7256e08d96df9d4958f5fb590134f2698e336638b8f` |

`below(6)` gives 0, 3 and 3 for these three blocks. OpenSSL computes block 0 when the key of the table stands in the place of `KEY`:

```bash
printf '\0\0\0\0\0\0\0\0' | openssl dgst -sha256 -mac HMAC -macopt hexkey:KEY
```

## Refusals

Every refusal is a `HarnessRefusal` with one of these codes and a sentence that repeats nothing of what was received.

| Code | Meaning |
| --- | --- |
| `file_not_readable` | A frame, a document, a release or a record is missing, no regular file, or larger than 16 MiB |
| `document_not_strict` | A document is not strict JSON or is larger than one MiB |
| `document_malformed` | A member is missing, unknown or of another form |
| `pin_invalid` | The pin is not a SHA-256 in lowercase hexadecimal |
| `frame_not_pinned` | The frame has another digest than the pin |
| `plan_changed` | A document of the plan has another digest than the frame lists |
| `custodian_is_author` | One name stands for the author and the custodian, in any letter case |
| `limits_invalid` | A bound is outside its range |
| `command_invalid` | The program has no absolute path, or an argument or a variable cannot be passed to a program |
| `step_not_startable` | The program or the folder of the step cannot be used |
| `proof_not_possible` | No connection works even before the isolation, so its absence would prove nothing |
| `isolation_not_available` | The system does not grant the namespaces, or the machine is not supported |
| `network_not_isolated` | The connection still succeeded, or failed for another reason, after the isolation |
| `processes_not_isolated` | The step would not have had a process namespace of its own |
| `sockets_not_refused` | The step would have been able to make a socket |
| `isolation_lost` | The isolating process was ended from outside while the step ran; there is no result |
| `name_invalid` | A name has another form |
| `already_committed` | The folder for a new secret exists already |
| `custody_not_usable` | The folder of a secret is open to others, belongs to somebody else or cannot be written |
| `commitment_not_in_frame` | The frame was sealed without the commitment to this secret |
| `already_released` | The secret was released before |
| `randomness_not_declared` | The frame holds no commitment |
| `release_missing` | The frame declares randomness and no release is given |
| `release_for_another_frame` | The release names another frame |
| `secret_not_committed` | The secret does not match the commitment in the frame |
| `stream_already_taken` | A stream was asked for twice |
| `bound_invalid` | A random number was asked for below a bound outside 1 to 2 to the power of 256 |

::: probantia_experiments.common.harness

::: probantia_experiments.common.launch

::: probantia_experiments.common.frame

::: probantia_experiments.common.custody

::: probantia_experiments.common.randomness

::: probantia_experiments.common.refusal
