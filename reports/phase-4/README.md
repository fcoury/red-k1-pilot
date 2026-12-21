# Phase 4 · Transactions and branching history

**Proceed to a bounded keyboard-editing trial.** The K1 history module matched every required Rust observation and met its time and storage budgets. Rust was faster on this workload. Both the document and its history are still local components, with no installation or production cutover.

## Try it

Run `env -u NO_COLOR python3 -B phase4/show.py` after following the [build instructions](../../phase4/README.md). The [recorded example](branches.txt) starts with “cat”, commits two adjacent insertions as one change, saves, undoes, then forks history.

```mermaid
flowchart LR
    root["cat · root"] --> first["cats! · saved"]
    root --> second["dog · alternate branch"]
    second --> third["dogs · recovered edit"]
```

The two redo children remain available until pruning. Redoing “cats!” clears the document's dirty flag. The demo then checkpoints “dogs” during an open transaction, continues typing “?”, and restores “dogs”. One undo returns to “dog”. The live transaction stayed open during capture.

Use `env -u NO_COLOR python3 -B phase4/show.py --paste` for the [multiline example](paste.txt). The Phase 1 K1 peer assembles two chunks split at CRLF. The Phase 4 session applies the normalized text to the Phase 3 buffer. Commit, undo and redo match the Rust history driver and the original Red keyboard trace for text, cursor, revision and dirty state.

## What the port owns

- [Edits](../../candidate/history/edits.k1) retain the original and replacement bytes, merge adjacent insertions and transform scalar anchors with left or right affinity.
- [The undo tree](../../candidate/history/tree.k1) owns transaction boundaries, history revisions and redo choices. Pruning discards alternate branches and compacts the newest part of the active path.
- [The session](../../candidate/history/session.k1) applies edits through Phase 3's existing mutation path. It restores the cursor and viewport after replay and keeps content equality separate from the saved history revision.
- A checkpoint owns an independent copy of the tree, text, saved baseline, marks and cursor. The Rust adapter serializes and reloads the undo tree. K1 copies its in-memory representation. These tests cover recovery behavior. They do not establish compatibility with existing session files or crash-safe persistence.

## Verification

| Build | Visible steps | Reserved steps | Malformed inputs rejected | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rust debug | 3,377 | 3,087 | 17 | 0 | 0 |
| Rust release | 3,377 | 3,087 | 17 | 0 | 0 |
| K1 debug | 3,377 | 3,087 | 17 | 0 | 0 |
| K1 optimized | 3,377 | 3,087 | 17 | 0 | 0 |
| K1 sanitizer flag | 3,377 | 3,087 | 17 | 0 | 0 |
| Clang AddressSanitizer on K1 | 3,377 | 3,087 | 17 | 0 | 0 |

- The [53 frozen histories](../../phase4/baseline.json) covered 6,464 steps per build. Both Rust profiles ran twice before translation and matched a separate [Python model](../../phase4/model.py). The comparator rejected all 11 injected failures and accepted timing and storage variations. No inherited failures appeared.
- [Seven original Red undo tests](rust-tests.log) passed. Each of the [debug](k1-debug.log), [optimized](k1-release.log) and [K1 sanitizer](k1-sanitize.log) builds passed five static and eight native tests. The separate AddressSanitizer build marked 110 emitted functions and verified load and store hooks. Precompiled runtime code is outside that coverage.
- A separate [3,840-step stress run](lifetime.json) tested 128 cycles of capture, overwrite, restore, pruning and reset. Every K1 cycle peaked at 1,223 bytes of reachable history allocations and returned to zero on reset. The counters alone cannot rule out a leak.
- The earlier Rust comparison suite and the Phase 3 public, malformed-input and boundary regression checks passed again. The Phase 3 module was unchanged.

## Performance and storage

The [scored run](measurement.json) used one 64 KiB document, 32 commits, a 16-node cap and 120 undo/redo pairs. Timing includes document changes, cursor restoration and dirty-state work, excluding output projection and transport. Each p95 is the 95th of 100 sorted measurements after 20 warmups. All samples are retained.

| Gate | K1 observed | Target | Rust context |
| --- | ---: | ---: | ---: |
| Undo p95 | 11.125 µs | < 1,000 µs | 1.959 µs |
| Redo p95 | 11.166 µs | < 1,000 µs | 1.875 µs |
| Peak retained history under pruning | 10,146 B | ≤ 65,536 B | Unmeasured |
| Peak retained history during 1,024 adjacent inserts | 2,240 B | ≤ 16,384 B | Unmeasured |

The typing transaction committed as one node containing one replacement. A single undo removed the entire insertion. Storage counts cover live node, edit and payload capacities. They exclude the document, checkpoint copies, allocator overhead and temporary buffers. K1 uses linear child lookup and copies the tree on capture. The timings apply to these specific workloads on a Mac with background activity.

## Independent review

Two readers inspected the frozen draft independently and cross-checked observations. The behavior reader reported 79,570 additional operations per build, including CRLF seams, nested forks, Unicode and repeated restore. The ownership reader reported 3,023 additional records per build and checked branch compaction, image ownership, allocation counters and malformed endings. Neither found a candidate discrepancy or an unresolved material risk within scope.

**Confirmed measurement limitation.** The frozen replay workload uses empty anchor slots. Both readers confirmed this. The [supplementary control](../../benchmarks/history_marks.py) changes the final edit to a longer replacement and verifies that all four marks move on every undo and redo. K1 p95 was 4.458 µs for undo and 4.416 µs for redo in [that separate run](marks.json). Different text lengths change the cost of dirty checking. This comparison cannot isolate the cost of marks. The frozen score was preserved.

## Scope and provenance

- Single-threaded, one live buffer, four anchor slots, one in-memory checkpoint, at most 512 KiB of document text and 512 nodes. The host supplies cursor triples. Full modal input, macro attribution, selective revert, session file encoding and live editor services are outside this trial.
- Rust `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, Phase 3 `6164bc7`, baseline `bb5a656`, reviewed and scored draft `e2db09a`. See [source and binary hashes](verified.json), [the agreement](../../phase4/contract.md) and [reproduction steps](../../phase4/README.md). Private inputs stayed outside Git and worker contexts. The shared OS account limits blind isolation.
- Apple Silicon macOS, Rust 1.99.1, K1 v2026.12.02. From 19:45:36 through 19:53:51 UTC on December 21, 2026, elapsed time was 8 minutes 15 seconds. Four roles, zero candidate repair rounds and no hosted fleet. Human time and model cost unavailable. Rollback is the unchanged Rust editor.
- For Phase 5, drive a small Vim journey through key events. Enter insert mode, type Unicode text, press Escape, apply a counted edit, then undo and redo. Verify mode, cursor, register contents, text and the number of history entries after each key before expanding to more operators.
