# Phase 4 · Branching history

This local trial exercises the [K1 history module](../migration/drivers/history/README.md) with the existing [Phase 3 document](../src/storage/document.k1). It covers logical edit groups, cursor snapshots, scalar anchors, alternate redo branches, capacity limits, saves and recovery of unfinished work. It does not install an editor or write a session file.

## Run from the pilot root

Use the [pinned checkout](../README.md#reproduce-on-this-mac) and Apple Silicon toolchain. If the Phase 3 Rust library is absent, first run `env -u NO_COLOR python3 -B phase3/build.py --lib`. The existing worktree already has those artifacts.

```fish
env -u NO_COLOR python3 -B phase4/build.py
env -u NO_COLOR python3 -B phase4/check.py
env -u NO_COLOR python3 -B phase4/lifetime.py
env -u NO_COLOR python3 -B phase4/show.py
env -u NO_COLOR python3 -B phase4/show.py --paste
```

The last command also requires the [Phase 1 release peer](../phase1/README.md). It splits a paste between CR and LF, normalizes the assembled text, commits the change, then checks undo and redo against both the Rust history driver and the keyboard replay previously captured from Red.

## Reading the checks

1. [The agreement](contract.md) defines every input, observable field and resource threshold. A supplied cursor triple is a host decision. The history owner preserves it, including viewport top.
2. [The Rust driver](oracle.rs) links the original library with the Phase 3 visibility changes. [The builder](build.py) extracts Red's scalar mark transformation from the pinned source. The driver projects stable node identities and revisions using the undo tree's existing serialization support.
3. [The Python model](model.py) computes a second set of answers using immutable strings, an independent tree and explicit anchors. [The harness](harness.py) checks step count, document bytes, individual replay triples, complete tree shape and all state fields in order.
4. [The original freeze](baseline.json) records hashes for public and reserved histories. Public generators are in [cases.py](cases.py). Only the coordinator has the private seeds. Changes after the first score need a new cohort and a versioned agreement.
5. [The checker](check.py) compiles fresh K1 programs and compares all public cases. It verifies separate Clang AddressSanitizer load/store hooks in addition to K1's own sanitizer configuration. Look in `.work/phase4/` for binaries, logs and run manifests.
6. [The lifetime check](lifetime.py) runs 128 cycles of checkpoint replacement, active recovery, branching, pruning and reset. The peak live history capacity must remain stable and reset must release the history allocations.

## Coordinator pass

Run after independent review and the final source freeze.

```fish
env -u NO_COLOR python3 -B phase4/check.py --score
env -u NO_COLOR python3 -B phase4/lifetime.py
env -u NO_COLOR python3 -B phase4/measure.py
```

Retain the first valid score. The [measurement](measure.py) checks every metadata result and replay triple against Red. It checks live text and topology at inspection steps. The correctness suite compares full live text and topology on every step. An in-memory checkpoint models recovery semantics, while compatibility with Red's on-disk session format belongs to a later trial.
