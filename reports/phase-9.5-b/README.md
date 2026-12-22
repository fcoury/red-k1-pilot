# Phase 9.5B · Editor state, open buffers and events

**Proceed with the next bounded batch.** The K1 editor now exposes workspace queries and cross-buffer document operations to explicitly granted Lua commands. This is the scoped [state and event trial](../../phase95b/contract.md) within Phase 9.5. It does not establish full API or shipped-plugin compatibility.

## Try the example

Follow [the workspace example](../../README.md#inspect-open-buffers). Open two files. Type in one and switch to the other. `:PeekBuffer` reports the unsaved byte count and revision without changing focus. `:OtherBuffer` returns to that file. `:WorkspaceSummary` includes edits from both buffers. None of these commands writes a file.

A workspace grant is powerful. It permits **reading and editing any open buffer**, moving the cursor and switching files. Only grant it to trusted scripts. Existing document grants still refer to the active buffer, and existing agent grants still expose the filtered buffer IDs and dirty flags. Loading a plugin does not grant any of these permissions.

## Ownership

- [Workspace dispatch](../../src/plugins/workspace.k1) binds an ordinary command to a plugin generation and queues immutable [captured state](../../src/plugins/snapshots.k1). A live [query](../../src/plugins/queries.k1) reads current K1 state after the host validates the command.
- [Document resolution](../../src/plugins/documents.k1) checks paths against already open documents. Reading another buffer keeps focus. Editing or undoing on that buffer selects it. A user switch, reload or intervening edit invalidates an older call. Every edit still goes through the editor's attributed history.
- [History queries](../../src/plugins/history.k1) distinguish per-file node order from workspace commit order. [Event dispatch](../../src/plugins/events.k1) delivers captured metadata to the registered generations. A callback can issue another request within the original command budget.
- [The Lua worker](../../native/plugins/src/bindings.lua) preserves the numeric request ID and the callback's place in the queue. If a callback selects buffer B before a command resumes, a following untargeted edit applies to B. A regression checks which file was edited even when both implementations end with the same file active.

## Results

The prior checkpoint was `7496bb4`. The [baseline](../../phase95b/baseline.json) at `02e217d` uses Rust Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, API 0.23.0. Both debug and optimized originals ran twice with fresh homes. Ten comparator mutations were rejected. A real Lua script that substituted a live query for a captured value also produced the wrong result as expected.

Two readers independently reviewed `b5640de` and repeated each other's observations. One repair round fixed callback timing, raw callback arguments, cursor origin and scrolling, Unicode line endings and whole-string widths. The [findings](../../migration/phase95/FINDINGS.md#batch-b) include the scope of the remaining differences. All 129 tested inputs matched commit `92ffef2dac313c078f88ceda6578e0294092528c`.

| Check | Result |
| --- | --- |
| [K1 versus Rust](verified.json) | 30 public and 24 held-out journeys per build. Compare the active file, revision, script result and saved bytes. |
| [Additional cases](regressions.json) | 28 per build covering review findings and controls. |
| [Callback traces](events.json) | Five event sequences per build compared to both Rust profiles twice. |
| [Interactive sessions](live.json) | Eleven per build covering grants, unsaved state, undo, two panes, selection, callbacks, example commands and delayed responses. |
| Native checks | Debug, optimized and K1 sanitizer builds passed 24 static and 102 runtime tests each. The separate Clang ASan build instrumented 576 K1 functions and the C host. Each worker profile passed 17 tests. Both Unicode profiles passed two width tests. |
| [Startup and files](health.json) | 19 CLI checks, 11 file and setting checks and eight PTY checks per build. The editor also passed a clean offline build and standalone smoke checks. |
| [Earlier checks](earlier.json) | History, keyboard, rendering, terminal, file, language, plugin and active-document suites passed on the final run. |
| [Keypress to flush](motion.json) | Both engines active, 320 cursor moves at 60 Hz. The Lua listener received all 320 in order. Excluding 20 warmups, median 0.180 ms and p95 0.292 ms under the 16 ms budget. |

**One intermittent result remains unexplained.** The earlier language-server regression missed the final `exit` after two saves once in release. The exact test subsequently recorded both saves, close, shutdown and exit in 12 isolated runs on this candidate and 12 on Phase 9.5A. The full four-profile suite passed on rerun with its original assertions. No LSP or child shutdown code changed. The editor-only macOS leak probe found zero leaked bytes after repeated edits, switches, history queries, reload and undo. Final required comparisons had no failures or skips.

The first diagnostic build failed because Apple Clang 21 expected an additional lifetime size operand. The [diagnostic adapter](../../migration/phase65/validate.py) retains the original markers and supplies the older unknown-size operand. This change affects diagnostic assembly only.

## Remaining work

- The [API register](../../migration/phase95/coverage.tsv) still lists partial and open entries. The [Lua interface](../../phase95b/abi.md) exposes selected fields. Theme dictionaries, history patch previews, exact user command labels and jump-list persistence remain open. Cursor positions clamp to valid editor lines.
- This batch supports command-scoped callbacks and Helix selection queries. It does not implement unrestricted guest tasks, all guest-language bindings, state restoration, disk-based open, scratch creation or all search and viewport events. Event listeners receive metadata without document text.
- The editor still uses Rust Unicode data and an optional Rust-hosted worker. No live agent, user plugin or account participated in the comparisons. The review used one local account with separate scratch directories.

See [reproduction commands](../../migration/README.md#phase-95b-checks) and [run 2](../../migration/phase95/runs/2.md). Roll back with the matched editor and worker from the unchanged `phase-9.5-a` checkout. No data or configuration migration is necessary.
