# Phase 9.5G.25 · Open exported matches in the current pane

**Enter opens the selected result and keeps the panel focused.** In the [demo](../../README.md#open-a-match-from-the-results-panel), press j and Enter to move to the second call at line 13, then G and Enter for line 39. The panel remains open for another jump. Escape returns to editing. Ctrl-W w refocuses the panel and q closes it.

## Permission and ownership

1. **Preserve read-only panels.** The G.24 focused-panel check grants picker opening and export together and expects Enter to leave the document alone. The [new option](../../src/cli/README.md#open-an-exported-match) requires explicit panel opening, export, picker opening and project search for the same startup Lua command. Discovered packages or configuration fields cannot authorize it.
2. **Copy the target on export.** The [K1 host](../../src/plugins/project-panel-open.k1) copies each relative scanner key, stable ID, absolute location, original byte offset and file stamp into the panel arena. The row can outlive a query and a rendered frame. Replacing the panel, closing it, retiring its owner or exiting releases those copies. Neither a truncated label nor the guest determines which file to read.
3. **Run the original callback.** The [worker](../../native/plugins/src/project_panel.lua) checks the exporting handle, turn, one-based index and ID, then calls the [Lua listener](../../reference/plugins/project_search.lua#L431). The listener searches the current items by ID. The worker accepts exactly one matching current-pane proposal for a present ID. An absent ID produces a null location. Extra messages, writes and nested host calls fail.
4. **Publish once.** K1 validates the [reply](../../phase95g25/abi.md) against the frozen row and checks the process, generation, grants, request, deadline, source buffer and pane. [G.19 staging](../../src/plugins/project-open.k1) rechecks file identity, visibility, saved bytes and UTF-8 byte coordinates. Queued cancellation wins before publication. No history entry or save occurs. Dirty source buffers retain their own undo history.
5. **Keep the panel usable.** A changed, missing, excluded, private or dirty target produces a recoverable message. A malformed response or retired owner cannot publish. An explicit close during activation cancels the pending jump and uses the existing close sequence.

## Review and repairs

The [Rust observations](../../phase95g25/baseline.json) were frozen at `b715322`. Two runs per Rust profile agreed. The comparator rejected 23 injected changes and a guest modified to choose the wrong row. Initial harness fixes accounted for a trimmed blank status row, combining accents, wide CJK characters and owner-only test settings. The original comparison expectations stayed fixed.

Two independent reviewers checked draft `e179d4f` and reproduced each other’s findings. The behavior review found incorrect destinations on Ctrl-J and Ctrl-K and ignored plain CSI-u Enter. The ownership review found a missed cancellation when Escape immediately preceded p. Both reviewers verified missed CSI-u cancellation. The [retained checks](../../phase95g25/review_activate.py) include both representations and small-terminal cancellation.

- **Repair 1.** The [panel decoder](../../src/cli/input.k1) handles Ctrl-J/K movement, Ctrl-G, unmodified Enter, Escape and Ctrl-C in raw and CSI-u forms. The panel has no preview shortcut. Treat legacy Escape followed immediately by p as cancellation and consume p to prevent an editor paste. Explicit CSI-u Alt-P stays inert. A pending activation keeps its cancellation keys under the resize prompt. Modified Enter remains inert by design.
- **Repair 2.** The Phase 6 sanitized screen build exposed a timing assumption in G.24's 42-row paging fixture. Forcing one row per scan reproduced the exact assertion. Four polls could also deliver at most 49 of 65 rows even on a fast machine. The [fixture](../../src/plugins/project-history-tests.k1) now runs until exhaustion and asserts byte progress. The 65-row regression and the forced-yield probe pass. Production scheduling and the original page assertions are unchanged.

## Verification

The coordinator checked all 709 inputs against `08087ff2be81f1d4262b136a7ceee37c6e655e1e` before scoring. The [run record](../../migration/phase95/runs/31.md) lists hashes and links to the [reproduction commands](../../migration/README.md#phase-95g25-checks). All required checks for this batch passed without skips.

| Check | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | 24 public and 16 reserved cases per build. All 160 passed across debug, release, sanitized and ASan K1. |
| [Extra comparisons](regressions.json) | 32 per Rust profile and K1 build, including multibyte columns, repeated activation, replacement and resizes. |
| [Review](review.json) | 18 Rust controls per profile and 53 checks per K1 build for key decoding, focus, permissions, guest behavior and cancellation. |
| [Live](live.json) | 94 per K1 build, repeated on the installed pair. Checks include delayed callbacks, forged replies, stale files, target reuse, history, dirty state and undo. |
| [Worker](channel.json) | Both profiles accepted repeated activation, replaced lists and the 500th row. Each rejected 41 invalid exchanges. |
| [Direct terminal](terminal.json) | 11 per build, including repeated opens, quit guards and interruption while searching, viewing and opening. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards, eight PTY checks per build and a separate clean offline build. |
| [Earlier suites](earlier.json) | 30 original Rust checks twice per profile and prior keyboard, history, rendering, language and plugin suites through G.24. |
| [Timing](motion.json) | Cursor p95 0.672 ms. Query echo p95 0.145 ms. The search settled in 109.3 ms including debounce. One export took 1.532 ms. Panel movement p95 0.111 ms. Enter to visible destination p95 1.678 ms. |

The 16 ms gate applies to ordinary cursor movement. At 60 Hz the harness issued 320 ordered cursor callbacks and 120 query edits, excluding 20 warmups each. Another 50 iterations measured alternating row changes to the selected background and Enter to the new cursor position. The first ten iterations were warmups. The [CPU samples](cpu.json) showed 43% and 55% idle before measurement and 18–72% during the run.

Debug, optimized and sanitized builds each passed 89 static and 434 native K1 tests. ASan instrumented 1,266 K1 functions and the native port. Both worker profiles passed 72 tests and both bridge profiles passed six. The [macOS leak check](leaks.py) found no leaked bytes and restored terminal settings after six cycles of export, activation, close and reload.

## Earlier suite retries

The final replay covered all 148 earlier scripts. The first queue stopped after three scripts when the fixture failure required a rebuild. Its results are excluded. On the final build, 145 scripts passed in the initial run. Two failed and one follow-on script waited for a successful repeat. Both original failures involved a single terminal capture. The evidence is consistent with timing under load, but does not establish the precise cause.

- **G.7 symbol ranking.** In `rank-7`, Rust debug and release showed different intermediate row orders. The final cursor agreed. Six isolated Rust runs and all four K1 builds then matched, including the destination at 5:4. Repeating `phase95g7/regressions_y.py` unchanged passed 55 comparisons per build.
- **G.18 project search.** In `class`, the K1 release status showed three matches but the capture included only 1:1. Sixteen independent repeats across Rust and K1 showed all three positions, including 3:1 and 4:1. The unchanged `phase95g18/review_find.py` and `phase95g18/regressions_find.py` passed 22 review cases and 24 additional searches per K1 build.

No expected output, timeout or frozen witness changed for either repeat.

## Limits and rollback

- **Safety differences.** Rust can open changed content or a blank buffer for a missing path. K1 refuses stale targets. Rust opens synchronously. K1 accepts cancellation until it publishes a checked destination. Press Escape again to return to editing after canceling a pending open.
- **Scope.** Only plain Enter opens a row, always in the current pane. No panel mouse activation, split activation, session restoration, extra file visibility or general panel API. A changed query can leave an old row visible but inert. Re-export to refresh the list.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) have working examples. Agent, Git and neotree still fail to load. Each Rust profile passed 39 shipped tests. [Ungranted diagnostics](diagnostics.json) remain separate. The register has 151 partial and 107 open entries. The [G.5 wrapped-line guide difference](../phase-9.5-g-5/README.md#remaining-differences) remains. The worker runs in a separate process without an OS sandbox.
- **Rollback.** Omit `--grant-project-panel-open` to retain the read-only panel. Restore both saved G.24 binaries or rebuild them at `phase-9.5-g-24`. Activation adds no persistent state.
