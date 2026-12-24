# Phase 9.5G.27 · Scroll Project Search Results

**The wheel moves the list under the pointer without taking focus or opening a match.** In the [240-match demo](../../README.md#scroll-project-search-results), the first downward notch puts match four at the top and highlights match seven. The source stays at 1:1. Enter opens the marked result at `ink.rs` line 18, column 5. Read-only panels also scroll.

## Input and ownership

1. **Decode a vertical notch.** The [terminal decoder](../../src/cli/input.k1) accepts SGR buttons 64 and 65, including Shift, Alt and Control combinations. The pinned Rust terminal treats both M and m as wheel events for these buttons. Ordinary releases, horizontal scrolling, motion and invalid reports remain inert. The new input variant only applies to an eligible panel.
2. **Keep focus.** The [workspace](../../src/plugins/project-panel-press.k1) shares hit testing with G.26. The title and list rows respond, but the divider and two status rows do not. A visible panel can scroll while the file is active. An unfinished Vim g, search, command line, picker, pending activation or hidden panel blocks wheel routing. Existing terminal capture and breadcrumb permissions are unchanged.
3. **Bound the offset first.** [Rust](../../reference/src/plugin/panel.rs#L3091) bounds the new viewport before adjusting the highlight. [K1](../../src/plugins/project-panel.k1) now uses a single implementation for wheel and page keys. An unchanged offset preserves the selected row. When the viewport moves, the nearest permitted row respects `scrolloff`, capped to keep space for a selection. Keyboard paging still overlaps by two rows.
4. **Separate scrolling from opening.** A wheel does not send a worker message, add a click, change a file or record history. Double-click still requires two presses on the same exported match within 400 ms. Scrolling can move that match to another cell. Enter and double-click still use [G.25 file validation](../../src/plugins/project-panel-open.k1).

## Review and repairs

Both Rust profiles agreed twice on the [frozen baseline](../../phase95g27/baseline.json) committed at `ea74c76`. The comparison rejected 26 injected faults, reversed wheel input and an altered Lua guest that opened the wrong row. Independent reviewers examined draft `4228b1f` and reproduced each other’s findings. One repair round addressed the following cases.

| Observation | Correction |
| --- | --- |
| The behavior reviewer found that quoted keys silently fell back to three rows. A quoted and an unquoted setting could coexist. Rust also accepts `-0`. | Normalize the supported key before duplicate detection. Accept nonnegative decimal values through the signed 64-bit maximum, including signed zero. |
| The ownership reviewer demonstrated an incorrect jump after growing a 10-row terminal to 26 rows at the bottom of 44 matches. With `mouse_scroll_lines = 0`, the draft opened match 44 while Rust opened 41. | Even a zero step must refit an offset left outside the valid viewport after growth. Zero adds no movement of its own. |
| Both reviewers confirmed a pending Vim g kept Rust’s list in place, while the draft scrolled. | Leave the wheel with the pending command. Preserve movement counts and operators when the panel can scroll. |
| Rust panicked in both profiles when eight matches, `scrolloff = 100` and a change from 10 to 50 rows inverted the selection bounds. | Bound the first allowed result to the last available one. A K1-only regression verifies that the panel survives and opens match eight. |

The [review harness](../../phase95g27/review_wheel.py) uses short temporary roots so the line and column suffixes remain visible alongside both breadcrumb layouts. One initial probe tried to close the panel with a register prefix still active and timed out. The retained controls complete pending motions before teardown.

## Verification

The coordinator verified all 740 inputs against `1bf23b44dfb3951500d8080b5db47d023c11d347` before scoring. [Run 33](../../migration/phase95/runs/33.md) includes evidence hashes and links to [reproduction commands](../../migration/README.md#phase-95g27-checks). All required G.27 checks passed without skips.

| Check | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | 24 public and 16 reserved cases per K1 build. All 160 passed across debug, release, sanitized and ASan builds. |
| [Extra comparisons](regressions.json) | 32 per Rust profile and K1 build covering terminal size, modifiers, margin bounds, resizing, paging and opening. |
| [Review cases](review.json) | 31 controls per Rust profile and 80 checks per K1 build including mode preservation, configuration and partial input. |
| [Live interactions](live.json) | 118 per K1 build and again on the installed pair. Includes inactive, read-only, dirty, changed and missing targets, late replies and the 500-row limit. |
| [Protocol](channel.json) | Six traces per build. The wheel sent no request. A later authorized Enter or double-click sent one checked activation for the correct row. |
| [Terminal](terminal.json) | 14 per build including selection, reverse scrolling, focus, narrowing, cancellation, shutdown and plugin retirement. |
| [Health](health.json) | 19 CLI checks, 11 file and config guards and eight direct terminal checks per K1 build. A clean offline build also passed. |
| [Earlier suites](earlier.json) | Four 30-case Rust runs, history, keyboard, rendering, language services and plugin batches through G.26. |
| [Timing](motion.json) | Ordinary cursor p95 0.358 ms. Query echo p95 0.193 ms. Search completion 115.9 ms including debounce. One export took 1.615 ms. Wheel to visible selection p95 0.367 ms. Enter to visible destination p95 1.909 ms. |

The 16 ms gate applies to ordinary cursor motion. The harness ran 320 ordered callbacks and 120 query edits at 60 Hz, excluding 20 warmups each. A further 50 wheel and Enter pairs checked the first displayed result, the highlighted background and the exact destination. The first ten pairs were warmups. The [CPU samples](cpu.json) showed 72% and 73% idle before measurement and 51–60% idle during the run.

Debug, optimized and sanitized builds each passed 98 static and 459 runtime K1 tests. ASan instrumented 1,279 K1 functions and the native port. Both worker profiles passed 72 tests and both text bridge profiles passed six. The [macOS leak test](leaks.py) restored terminal settings and reported zero leaked bytes after six cycles of scrolling, activation, closing and reloading.

## Earlier suite retries

Of 158 earlier scripts, 149 passed in the first scheduled run. Three failures required repeats, and six follow-on scripts ran separately after their groups stopped. All 158 then had passing results. No expected outputs, input sequences or timeouts changed.

- **G.4 session restore.** The original Rust terminal received the quit command in Insert mode during `dirty-selection`. A focused repeat reproduced it. A separate timing probe observed Rust debug reach the edited Normal state in 569 ms under contention and 208 ms later. The unchanged [session suite](../../phase95g4/regressions_x.py) passed all 25 round trips per build.
- **G.5 wrapped motion.** Rust debug sampled 1:1 after `50j` while release had reached 51:1. Both ended at 49:131. The first repeat reproduced the timing difference. Direct probes measured 609 ms to see 51:1 in Rust debug under contention and 164 ms later. All 19 [wrapped-line comparisons](../../phase95g5/regressions_v.py) passed on rerun. Both Rust issues also appeared in [G.19](../phase-9.5-g-19/README.md#earlier-suite-retries).
- **G.8 large outlines.** The K1 debug terminal reported a plugin command failure during one of the two limit tests. The initial trace does not identify which. Both 4,096 and 4,097 symbols passed in focused debug probes. The [original script](../phase-9.5-g-8/terminal_v2.py) then passed all 23 cases across both Rust profiles and all four K1 builds. The exact cause remains unproven.

The G.7 symbol suite ran after the other groups to avoid the partial captures recorded in [G.26](../phase-9.5-g-26/README.md#earlier-suite-retries). Its 55 comparisons passed on the first attempt.

## Limits and rollback

- **Scope.** Only Project Search Results consumes vertical wheel reports. Mouse scrolling in the document, general panels, and saved panel restoration remain outside this batch. The setting is a root decimal integer in the supported configuration subset.
- **Inherited editor differences.** The G.26 and G.27 Vim pilots both stayed in Normal mode on v. Rust entered Visual. The wheel preserved the prior mode in each case. K1 preserved actual Helix Select mode in a separate check. Rust keymap prefixes such as z and Space that K1 lacks can also affect wheel routing.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) have working examples. Agent, Git and neotree still fail to load. Each Rust profile passed 39 bundled tests. [Ungranted diagnostics](diagnostics.json) remain separate. The register has 151 partial and 107 open entries. The [G.5 wrapped-line guide difference](../phase-9.5-g-5/README.md#remaining-differences) remains.
- **Rollback.** Set `mouse_scroll_lines = 0` to disable the wheel step. Restore both G.26 binaries or rebuild at `phase-9.5-g-26` to revert the feature. No stored plugin data needs conversion.
