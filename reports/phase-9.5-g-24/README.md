# Phase 9.5G.24 · Keep completed searches beside the editor

**Ctrl-Q exports a completed Find in Files search to a read-only panel.** The [temporary demo](../../README.md#keep-find-in-files-results-beside-the-editor) finds 28 calls to `sky.stroke`. Press Escape to dismiss the picker and browse the results. G moves to the last match, at line 39, byte column 5. Escape returns to editing. Ctrl-W w refocuses the list and q closes it.

## Permission and ownership

1. **Grant one command.** [The CLI](../../src/cli/README.md#export-project-search-results) requires `--grant-project-panel` and `--grant-project-search` for the same owner and command. The original [Lua action](../../reference/plugins/project_search.lua#L367) creates, populates and focuses a 64-column panel. The picker stays open. Elsewhere Ctrl-Q runs the ordinary quit guard.
2. **Check the response.** The [worker](../../native/plugins/src/project_panel.lua) checks the binding, three calls, dense row order, IDs, paths and text against its private copy. The [protocol](../../phase95g24/abi.md) returns only the identifiers, count and layout. [K1](../../src/plugins/project-panel.k1) validates the owner, generation, callback, search, export number, selected index, process and deadline. No new scan, guest path or file read is needed.
3. **Keep a snapshot.** Copy the host’s absolute path, one-based line and UTF-8 byte column, and matching text into a bounded arena owned by the plugin generation. Edits to the query or files leave that snapshot alone. Re-export replaces the list and resets selection. Closing it calls the original [close listener](../../reference/plugins/project_search.lua#L431) with the exporting picker’s identity. Replacement, close, retirement and shutdown release the arena.
4. **Respect editor focus.** The [window manager](../../src/window.k1) reserves the right side before laying out splits and headers. The [painter](../../src/ui/project-panel.k1) clips at whole graphemes and uses the active palette for the selected row. The two status rows and the picker keep the terminal width. Navigation uses the current scrolloff and viewport height.

## Review and repairs

The [Rust baseline](../../phase95g24/baseline.json) was frozen at `87829aa` before integration. Both Rust profiles agreed twice. The comparator rejected 23 injected changes and a guest that swapped two rows. Independent behavior and ownership reviewers tested `75194ee` and reproduced each other’s findings. [Their regression cases](../../phase95g24/review_panel.py) run alongside [worker transcripts](../../phase95g24/channel_panel.py).

| Finding | Repair and retained evidence |
| --- | --- |
| Ctrl-Q followed by Enter or a split and immediate Escape or Ctrl-C could open a file and write history. | Check unread picker events before publishing. Held turns, single bursts and controls without export preserve the source and both histories on cancellation. Rust completes the open synchronously. K1 preserves the cancellation window from G.19 and G.20. |
| At 120 columns the panel covered the active right split. Escape then hid the panel. | Share the available width across pane layout, hit testing and reported geometry. Compare both panes at 120 and 140 columns in both themes before and after focus changes. |
| Guest replacements for math.type and string.lower could conceal a fractional row or duplicate Ctrl-Q. | Give the guest its own library tables and capture the private array metatable before guest initialization. Both original and disguised invalid cases fail. The host always owns displayed text. |
| Close silently acknowledged an attempted message. A further direct probe found an error reply carrying a rejected export’s message. | Reject extra effects on close and discard attempted export effects even if the action aborts. Test missing, repeated, redirected and message-producing closes. |

The first repair addressed all four confirmed findings. The direct PTY guard test needed to finish processing Escape before sending another Ctrl-Q. It now checks a panel movement first. A refocus test waits for the second picker to disappear. The invalid-binding controls expect ordinary command failure before a picker opens and owner retirement after a failed suspended callback. The original expectations stayed fixed.

**Second repair.** The first candidate, `12f8abe`, passed 96 public comparisons. Reserved debug then timed out waiting for a panel title. Rust replay matched the original commitments. A fresh 32-row example showed that the picker covered row zero in a short terminal. Escape revealed an intact panel. K1 now keeps row zero free and moves shortcuts into the border when necessary. Six additional review cases cover widths from 80 to 120 columns, with the preview both enabled and hidden. Both Rust profiles agreed twice on 16 [fresh reserved projects](../../phase95g24/baseline-v2.json). Scores below exclude the first candidate.

## Verification

The final [candidate](verified.json) is `6f58ff761a44771b2ff3b4191827a9869fdc0f3d`. All 692 inputs matched Git before reserved scoring. [Run 30](../../migration/phase95/runs/30.md) records hashes and the [reproduction commands](../../migration/README.md#phase-95g24-checks). All panel checks passed without skips.

| Check | Observed result |
| --- | --- |
| [Frozen cases](verified.json) | 24 public and 16 reserved per K1 build across debug, release, sanitized and ASan. All 160 comparisons passed. |
| [Additional comparisons](regressions.json) | 32 per Rust profile and K1 build. Includes Unicode byte columns, paging, repeated exports, resizing, edits and themes. |
| [Review](review.json) | Ten Rust controls per profile and 43 checks per K1 build. |
| [Live](live.json) | 87 per build, repeated on the installed pair. Includes delayed and forged replies, loss of the worker, 500 rows, typeahead, permission boundaries and unchanged files. |
| [Worker](channel.json) | Both profiles exported 500 rows and rejected 59 malformed exports or registrations and 14 invalid closes. |
| [Terminal](terminal.json) | Eight per build including rapid dismissal, normal and guarded quit, and interruption while idle, searching or displaying the panel. |
| [Health](health.json) | 19 CLI checks, 11 guards and eight direct PTY checks per build. A clean offline build passed separately. |
| [Earlier suites](earlier.json) | Four 30-case Rust runs and earlier editor, keyboard, rendering, language and plugin suites through G.23. |
| [Timing](motion.json) | Cursor p95 1.378 ms. Query echo p95 0.532 ms. Search completion 112.0 ms including debounce. Ctrl-Q to the panel title 1.976 ms in one trial. Panel movement p95 0.416 ms. |

The 16 ms gate applies to cursor movement. The 60 Hz runs measured 320 ordered callbacks and 120 query edits, dropping 20 warmups from each. Panel movement used 50 alternating j and k presses and dropped ten warmups. Each measured frame had to show the new row’s selected background. The [CPU samples](cpu.json) showed 22% and 17% idle just before measurement and 2–20% during the run.

Debug, release and sanitized K1 each passed 88 static and 427 runtime tests. ASan instrumented 1,256 K1 functions and the native code. Both worker profiles passed 71 tests and both text bridge profiles passed six. The [macOS leak check](leaks.py) restored terminal settings and found zero leaked bytes after six export, dismissal, close and reload cycles.

## Earlier suite retries

All 143 earlier scripts passed on the first run against `6f58ff7`. The obsolete run against `12f8abe` had completed 63 scripts when the short-window failure called for a new build. The full replay started over and used only the corrected binaries. The first Rust replay also logged a system profile timeout for the Activation Lock status. All four baseline runs completed successfully. The final Rust replay ran without that warning.

## Limits and rollback

- **Timing.** Rust can export an empty or partial list while a search is pending. K1 consumes Ctrl-Q during pending work and preserves the previous snapshot. Press Ctrl-Q again when the count settles. A confirmed empty query, miss or error can export an empty list.
- **Display.** Paths and text share 64 columns. Long paths can clip the match. When there is too little space for ten columns per pane plus dividers, editing hides the list until refocused.
- **Scope.** Enter in the panel does not activate a row. Panel persistence, restoration, general plugin panels and wider file visibility remain open. The worker is a separate process without an OS sandbox.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) have working examples. Agent, Git and neotree still fail to load. Each Rust profile passed 39 shipped tests. [Diagnostics without grants](diagnostics.json) remain separate. The register has 151 partial and 107 open entries. The inherited [G.5 wrapped-line issue](../phase-9.5-g-5/README.md#remaining-differences) remains. After `16G` on long indented lines, Rust initially paints 12 guides and K1 paints 22.
- **Rollback.** Restore the G.23 editor and worker together or rebuild both at `phase-9.5-g-23`. Export introduces no persistent setting or panel state.
