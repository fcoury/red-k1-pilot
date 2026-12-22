# Phase 9.5A · Editing the active document from Lua

**Proceed to batch B.** The editor ran Red's unmodified [Lua edit template](../../examples/plugins/edit.lua) with real, unsaved buffers. MarkDocument inserts a mark. UnmarkDocument removes only its own latest transaction. [Try it in a scratch buffer](../../README.md#try-a-document-edit).

This closes the first three units of [Phase 9.5](../../migration/phase95/PLAN.md). Full host compatibility and live agent integration are still open. [The register](../../migration/phase95/coverage.tsv) keeps these three calls and the array helper partial pending broader engine and invocation coverage.

## Implementation

- [The worker](../../native/plugins/src/lua.rs) translates Lua `documents.snapshot`, `documents.apply` and `documents.undo` calls into correlated subrequests and waits for an answer. Terminal input continues independently. Existing agent grants cannot read or edit the document.
- [The K1 host](../../src/plugins/documents.k1) binds an explicit `--grant-documents OWNER/COMMAND` to the active generation, buffer, command and revision. [Validation](../../src/plugins/edit-requests.k1) uses Unicode scalar coordinates, checks every expected preimage and range and accounts for CRLF joins before the first mutation.
- [The buffer](../../src/buffer.k1) commits all changed replacements in a single [history transaction](../../src/history/edits.k1). History owns the plugin name, generation, label and ID. Regular undo and redo, dirty state, language servers and change observers see the edit. An explicit write is still required to persist it.
- [The process adapter](../../src/platform/services.c) uses bounded local Unix streams for child communication. This fixed a timeout observed with a 512 KiB snapshot under the old pipe capacity. The three-second command deadline did not change.

## Verification

The reference is Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, API 0.23.0. The [plan](../../ROADMAP.md) was checkpointed at `fad6b2b` after `phase-9` at `c4746b6`. The [independent baseline](../../phase95/baseline.json) was frozen at `2747dae`. Two readers challenged `9ecc68e` independently and reproduced both issues in one another's tests. A single repair round produced `086d920de50f59f67041f0f9cfa67eb7c46ccfae`. See [the findings](../../migration/phase95/FINDINGS.md) and [reproduction steps](../../migration/README.md#phase-95a-checks).

Each original case ran twice in each Rust profile using the original detached editor through `plugin try`. The harness rejected six incorrect or missing results and caught a modified Lua handler inserting the wrong mark. The K1 test compared return notices, exact saved bytes and an independent revision probe, and checked unsaved state before writing. Held-out inputs remained outside Git and worker contexts. Workers shared one OS account with separate scratch directories.

| Check | Observed result |
| --- | --- |
| [Candidate and host hashes](verified.json) | 108 inputs matched the reviewed commit, including four editor builds and the debug and release VM sources. |
| [Document comparisons](verified.json) | 21 public and 20 reserved cases per build. All matched. |
| [Review regressions](regressions.json) | 29 per build. Includes both directions of unchanged edits, alias paths and undo revisions. |
| [Terminal probes](live.json) | 15 per build. Includes late replies, unload, reload, switch and return, cross-owner undo, permission denial, LSP reconstruction and overflow without a partial write. |
| [Startup and file safety](health.json) | 19 CLI checks, 11 file or settings checks and 8 PTY checks per build. Also passed an independent offline editor build. |
| Native tests | 23 static and 87 runtime tests per debug, optimized and K1 sanitizer build. Clang ASan covered 518 K1 functions plus the C port. The worker passed 14 tests per profile and Clippy with warnings denied. |
| [Earlier suites](earlier.json) | Protected Rust observations, history, keyboard, rendering, terminal sessions, files, language tools and the Phase 9 plugin host all passed. |
| [Key-to-flush latency](motion.json) | Both guest engines active. Across 320 motions at 60 Hz, excluding 20 warmups, median 0.203 ms and p95 0.427 ms. The p95 budget was 16 ms. |

All required runs finished with zero failed or skipped checks. The first keyboard attempt stopped when the old dependency guard detected the history change. After versioning that one source hash, the original comparisons passed unchanged. macOS `leaks` reported zero leaked bytes at exit for a release editor session with repeated mark and undo, reload, unload and replay. The leak probe covered the editor process only.

## Limits and rollback

Only explicitly granted ordinary Lua commands can use this active-buffer API. The grant follows the owner and command names, so load and reload trusted scripts only. The pilot accepts 32 document calls per command, 256 edits per apply and a maximum of 512 KiB for each incoming worker frame and each intermediate document. A reload starts a new owner generation. Strict handling of malformed fields and access to other open files still differ from Red. The optional worker still depends on Rust. No live provider was contacted.

The [run ledger](../../migration/phase95/PROGRESS.json) preserves the batch decision. To roll back, omit the new flags and build both executables from the preserved `phase-9` snapshot in a separate checkout. Keep the original Rust editor available throughout the migration.
