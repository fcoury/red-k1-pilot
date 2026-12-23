# Phase 9.5G.9 · Workspace symbols

**Red's original workspace symbol picker now searches across authorized startup files in K1.** [Try the two-file demo](../../README.md#search-symbols-across-files). Run `:LspWorkspaceSymbols`, type `distance` and press Enter. The picker opens `geometry.rs` at line 10, column 8. Use the same command to return to `main`.

## What the command can do

- **Search.** The [startup grant](../../src/cli/README.md#workspace-symbol-permission) is independent of document symbols, broad workspace access and agent permissions. The editor requests an empty query immediately. Input filters the current rows while the Lua plugin waits 100 ms before another server search.
- **Replace results.** The [guest adapter](../../native/plugins/src/workspace_symbols.lua) keeps callbacks and private selection rows in the worker. [K1](../../src/plugins/workspace-symbol-timers.k1) tracks which query, timer, request and visible list belong to the current command. A keystroke invalidates previous work immediately, including responses that arrive before the timer fires.
- **Navigate.** The host matches exact known URIs, checks UTF-16 ranges and removes unauthorized results before delivering data to the guest. It checks the [displayed target](../../src/plugins/workspace-symbols.k1) and live worker again before moving the cursor. A selection racing a replacement still belongs to the rows the user saw. The editor uses in-memory buffers and preserves unsaved edits.

## Comparison and review

The previous checkpoint was `2c78a09`. The [frozen comparison](../../phase95g9/baseline.json) at `70b334c` used Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Both original profiles agreed twice with the unchanged script and a local stdio server. The comparison rejected 13 altered observations and detected an actual plugin mutation that substituted a symbol label.

Two independent readers tested draft `0716e79` against Rust, cross-checked their findings, and reported reproductions. The coordinator verified the [differences](../../phase95g9/review.md). One repair round fixed Ctrl-J/K, Ctrl-D/U, repeat search on empty Backspace and workspace column priorities. The layout now measures the widest filtered row and keeps the annotation ahead of the path hint.

## Results

All 404 scored inputs matched candidate `34579eaf4fe470a4c5423c707fa5871fa055d179`. See [reproduction commands](../../migration/README.md#phase-95g9-checks) and [run 15](../../migration/phase95/runs/15.md).

| Check | Result |
| --- | --- |
| [Frozen comparison](verified.json) | 15 public and 16 reserved cases in four builds. All 124 matched with zero failures and skips. Checked queries, visible rows and order, preview content, status, file, cursor, mode and unchanged disk bytes. |
| [Extra journeys](regressions.json) | 24 per build against both Rust profiles. Covers nested paths, duplicate labels, Unicode, filtering and replacement sets through 1,024 rows. |
| [Out-of-order responses](stale.json) | Sent the newest reply first, then two obsolete replies. All six builds retained the correct row and jumped to the other file at 2:4. |
| [Keys and timing](controls.json) | Both originals and all four K1 builds exercised spinner animation, four Ctrl shortcuts, long annotations, a repeated empty query and the delayed search. |
| [Live probes](live.json) | 60 per build. Covered supersession, cancellation, edits, missing capabilities, foreign files, path changes, interrupted workers, forged fields and the two-file demo. |
| [Guest checks](channel.json) | Both workers checked timer order, cancellation, bad replies, old selections, kind filtering and truncation at 4,096 records. |
| [Editor health](health.json) | 19 CLI, 11 file and configuration guards and eight direct terminal checks per build. The clean offline build passed. |
| [Earlier checks](earlier.json) | Original Rust baseline, history, input, rendering, file, language and earlier plugin batches through G.8. |
| [Input latency](motion.json) | Cursor response p95 0.749 ms with 320 ordered notifications. Workspace filter p95 1.300 ms while typing and erasing 120 characters with the server withholding results. Both ran at 60 Hz with 20 warmups excluded. |

The typing run required exactly two requests and verified cancellation of both. The first request opened the picker. The second followed the last edit. Reported delays include terminal and fixture scheduling.

Debug, release and K1 sanitizer builds each passed 57 static and 263 runtime tests. Clang ASan instrumented 995 K1 functions and the native port. Each worker profile passed 47 tests. Each text bridge profile passed four. macOS leaks reported zero leaked bytes for the release editor after six searches, list replacements, cross-file jumps, reloads and unload. The terminal settings were restored and the installed binaries matched the verified pair. The installed editor passed the 60 live probes. A separate check opened `src/editor.k1` and `src/app.k1` with `--root src`, switched between them with `:bn` and exited cleanly.

The [combined-command check](combined.py) ran two 129-entry document outlines and two workspace searches in one plugin generation. It verified that the editor switched files, requested the next outline for the correct URI, jumped back and preserved both documents. All four builds passed. Repeat after verification with `env -u NO_COLOR python3 -B reports/phase-9.5-g-9/combined.py`.

## Retries and timing

- **Quick save.** The Phase 8 sanitizer test initially failed the server log check after the saved bytes matched on disk. We have no trace of the failing exchange. [Five direct retries](quick-save.json), including two sanitizer runs, each saw exactly one `didSave` with `Za\n`, then `didClose`, shutdown and exit. The unchanged suite then passed in all four builds.
- **Document picker.** The G.7 comparison intermittently missed the selection count or a row in a Rust terminal capture. A separate sanitizer edge check also missed a row. Direct checks of the trailing-line and disconnected-server cases showed the expected rows both initially and 300 ms later. The unchanged suite passed in isolation with 55 journeys, four error cases and two edge cases per build. Both intermittent failures remain unexplained.
- **Latency.** The [first run](motion-first.json) missed the 16 ms cursor target at 31.389 ms p95. Typing passed at 14.925 ms. The [interleaved comparison](compare-motion.json) using [the same cursor workload](compare_motion.py) measured G.8 at 1.760 and 29.447 ms and G.9 at 2.236 and 32.897 ms. Both versions crossed the limit once.
- **CPU load.** Two system samples showed 0% idle. The [repeat](quiet_check.py) waited for two readings with at least 10% idle CPU, then ran the unchanged test once. [Idle time](cpu.json) was 22% and 13% before the run and 4–20% during it. Both final measurements met the target. System load may have affected the timings. These samples cannot establish the cause or a change in speed between versions.

## Limits and rollback

- **Targets.** The server must support `workspace/symbol`. Only existing files explicitly opened at startup under the root are eligible. Files opened later and paths supplied only by the server are outside the grant. K1 retains at most 4,096 authorized entries within the existing 4 MiB host and 512 KiB worker message budgets. The original plugin filters symbol kinds. The picker count can exceed the locally visible matches.
- **Known differences.** K1 cancels obsolete requests and hides raw server errors that could disclose paths. Red can leave those requests in flight and display the original error. For nested files K1 shows the basename in the status bar. The full path and source text in the picker still disambiguate selections. The pilot uses its own dialog and one-line preview. Color, padding and surrounding preview height are outside the comparison.
- **Compatibility.** The [inventory](inventory.json) records seven bundled workflows and six blockers. The [ungranted diagnostic](diagnostics.json) is separate from actual terminal checks with grants. Both original profiles passed all 39 bundled tests. Of 258 API entries, 136 have partial evidence and 122 remain open. References, resolve-only locations, general dynamic pickers and separately authorized live services remain open. The [full phase gate](../../ROADMAP.md#phase-95-acceptance) remains closed.
- **Rollback.** Remove the workspace symbol flag. Keep the G.7 document symbol grant if desired. Restore both G.8 executables from the saved pair or rebuild from `phase-9.5-g-8`. Existing files and sessions need no conversion.
