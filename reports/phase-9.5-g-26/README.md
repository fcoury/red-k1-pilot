# Phase 9.5G.26 · Select and open results with the mouse

**A single left click selects a result. A double-click opens it if the command has permission.** In the [two-file demo](../../README.md#click-a-project-search-result), clicking Clouds highlights the second match while `start.rs` remains open. Double-clicking Ridge opens `ink.rs` at 14:5 and leaves the panel focused. No new grant or worker operation is required.

## Input and ownership

1. **Track only when needed.** The [terminal loop](../../src/main.k1) enables SGR button reporting for a visible results panel. Hiding the panel in a narrow window, closing it or retiring the owner releases tracking unless a breadcrumb grant needs it. The application restores terminal modes on exit.
2. **Convert coordinates once.** The [decoder](../../src/cli/input.k1) reads a complete left press in one-based terminal cells. A partial report expires on a change of view or owner. The [panel](../../src/plugins/project-panel-press.k1) and [painter](../../src/cli/paint.k1) share the visibility check. The title occupies row zero. The next row selects the first visible result. Scroll offsets are applied before testing identity. The separator and bottom two rows stay outside the hit area.
3. **Remember one press.** [Rust](../../reference/src/plugin/panel.rs#L5825) pairs identical panel and row IDs within 400 ms, inclusive. In K1 the index is stable inside an immutable export. The panel owns that index and a monotonic timestamp. The second column can differ. Another row starts a new pair. A title or blank-cell press focuses the panel without moving the selection and clears the prior press. A successful pair cannot be reused by a third press.
4. **Reuse checked opening.** Selection stays local. A double-click calls [G.25 activation](../../src/plugins/project-panel-open.k1), the same path as Enter. The original Lua callback checks the current search items. K1 checks the owner, grants, exact saved target, destination pane, deadline and cancellation before opening. Neither history changes. An ungranted panel remains read-only.

## Review and repairs

The [comparisons](../../phase95g26/baseline.json) were frozen at `fdbe8f4`. Two runs of each Rust profile agreed. The comparator rejected 23 injected changes and an altered guest that activated the wrong result. The additional status-line probe refocuses a visible row before q because Rust changes focus on a footer press. Direct PTY probes wait for the closing picker’s busy indicator to clear before sending input.

The ownership reviewer found that control and high bytes inside a truncated mouse report could escape into editing in draft `1366672`. The behavior reviewer confirmed the edit and found that an embedded carriage return could open a file. Both readers reproduced both outcomes. In Insert mode a NUL followed by the report suffix inserted `4M` and made the file dirty. With the panel focused, the carriage return opened the first result. Rust did neither.

One repair round changed the decoder and its tests. Invalid bytes stay in the damaged report through its final marker. A nested mouse press cannot complete a pair. An embedded paste is discarded through its end marker without suspending callback deadlines. A follow-up check caught the first characters of a command being lost after cancellation. The repaired decoder preserves subsequent commands and ordinary paste. The [review suite](../../phase95g26/review_click.py) covers recovery, cancellation, real terminal tracking, simultaneous breadcrumb grants and both split layouts.

## Verification

The coordinator verified all 725 inputs against `4b4c0ca72dcfab169571106c49b6a7eeecb0d623` before scoring. See [run 32](../../migration/phase95/runs/32.md) for hashes and [reproduction commands](../../migration/README.md#phase-95g26-checks). Required checks passed without skips.

| Check | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | 24 public and 16 reserved per build. All 160 passed across debug, release, sanitized and ASan K1. |
| [Extra comparisons](regressions.json) | 32 per Rust profile and K1 build. Includes scroll offsets, Unicode widths, modified left presses and resizes. |
| [Review](review.json) | 43 controls per Rust profile and 78 cases per K1 build. |
| [Live](live.json) | 111 per build and again on the installed pair. Includes delayed and forged replies, changed files, partial reports, dirty buffers, undo and permission boundaries. |
| [Protocol](channel.json) | Six full editor-to-worker checks per build. No activation request on selection or read-only double-click. One validated request on an authorized pair, including after replacement and in a 500-row list. |
| [Terminal](terminal.json) | 12 per build, including tracking transitions, narrow windows, partial input, plugin retirement and signal cleanup. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards and eight direct terminal checks per build. A clean offline build also passed. |
| [Earlier suites](earlier.json) | Four 30-case Rust runs, history, keyboard, rendering, language services and plugin batches through G.25. |
| [Latency](motion.json) | Ordinary cursor p95 0.614 ms. Query echo p95 0.232 ms. Search completion 111.9 ms including debounce. One export took 1.909 ms. First press to visible selection p95 0.229 ms. Second press to cursor placement p95 2.015 ms. |

The 16 ms gate applies to ordinary cursor movement. The 60 Hz harness ran 320 ordered callbacks and 120 query edits with 20 warmups excluded from each. A separate 50 pairs alternated between two rows. After ten warmups, the first press had to display the selected background and the second had to display the destination position. The [CPU samples](cpu.json) showed 28% and 26% idle before measurement and 16–44% during the run.

Each debug, optimized and sanitized build passed 94 static and 446 runtime K1 tests. ASan instrumented 1,274 K1 functions and the native port. Both worker profiles passed 72 tests. Both text bridge profiles passed six. The [macOS leak check](leaks.py) restored terminal settings and found no leaked bytes after six export, mouse opening, close and reload cycles.

## Earlier suite retries

The first run passed 152 of 153 scripts. G.7 [symbol-picker regressions](../../phase95g7/regressions_y.py) produced three incomplete captures during concurrent work.

- **rank-18.** The release frame showed four entries and no preview while its count was five. The cursor still reached 5:4.
- **rank-6.** The first repeat captured an incomplete Rust row without its position.
- **rank-11.** Limiting the suite to one case at a time while other workloads continued still captured a partial sanitized frame. One row appeared twice, the preview was missing and the destination matched at 1:4.

Each case agreed in six isolated Rust trials and all four K1 builds. After the other terminal workloads stopped, the original script with its original concurrency passed all 55 additional comparisons in each K1 build, including the error and connection checks. The comparison, cases and timeouts were unchanged. The failures are consistent with sampling during a redraw. Their exact cause remains unproven.

## Limits and rollback

- **Scope.** Only SGR left presses on visible project results participate. Use keyboard paging to scroll. Wheel input, general editor clicks, arbitrary plugin panels and panel persistence remain separate work. Modal prompts, edits and pending operations suppress panel hits.
- **Intentional differences.** Each replacement export starts a fresh click sequence. Clicking the status line can blur the panel in Rust. K1 ignores that press. Existing G.25 checks reject missing or changed targets and preserve the cancellation window before navigation commits.
- **Terminal input.** Mouse reporting can affect native text selection. A damaged report ending in cancellation may still have trailing decimal parameters and an M or m terminator. The decoder treats those bytes as report data until a new input boundary.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) have working examples. Agent, Git and neotree still fail to load. The Rust profiles passed 39 bundled tests each. [Diagnostics without grants](diagnostics.json) remain separate. The register has 151 partial and 107 open entries. The [G.5 wrapped-line guide difference](../phase-9.5-g-5/README.md#remaining-differences) remains. The worker runs in a separate process without an OS sandbox.
- **Rollback.** Close the panel to end its mouse capture. Omit `--grant-project-panel-open` for read-only selection. Restore the editor and worker together from the saved G.25 copies or rebuild at `phase-9.5-g-25` for keyboard-only panels. No state migration is required.
