# Phase 9.5G.14 · Clickable symbol breadcrumbs

**Click the name or icon of a visible symbol to jump to its declaration in the active file.** In the [temporary project](../../README.md#click-a-symbol-breadcrumb), press `7G` and click **Brush** in the top row. The cursor moves to line 4, column 10. File labels, separators and the truncation marker have no action.

## Permission and ownership

1. **Opt in.** Give `--grant-breadcrumb-jumps` to the same explicit Lua owner as the [file and symbol grants](../../src/cli/README.md#breadcrumb-navigation). The earlier grants stay read-only. The new grant enables terminal mouse reporting. The [decoder](../../src/cli/input.k1) handles a left press, including Shift, Alt and Ctrl variants, as one event.
2. **Locate a visible segment.** [Hit testing](../../src/plugins/breadcrumb-jumps.k1) and [painting](../../src/ui/breadcrumbs.k1) use the same clipped layout in display cells. A visible suffix remains clickable. The editor checks the file, cursor and window, then compares the ordered labels and IDs with the [enclosing ranges](../../src/plugins/symbol-chain.k1) from its own validated outline.
3. **Run the original handler.** The [worker](../../native/plugins/src/breadcrumbs.rs) receives the current window ID and full segment ID. It reconstructs the original action from the last published trail and the guest document ID. [barbecue.lua](../../reference/plugins/barbecue.lua#L741) retains colons inside the ID. The [Lua bridge](../../native/plugins/src/lua.rs) captures at most one proposed location. A failed handler cannot partially apply it.
4. **Validate and move.** K1 resolves the cell again before delivery and on reply. The owner generation, live child, window, file visit, revision, cursor and display must still match. The only allowed destination is the clicked symbol’s exact path and UTF-16 selection start. The [existing placement routine](../../src/plugins/symbol-picker.k1) moves the cursor and publishes the change. A click cannot edit, save, split, switch files or issue an arbitrary command.

## Review and repairs

The previous checkpoint was `phase-9.5-g-13` at `0867186`. The coordinator froze [the first baseline](../../phase95g14/baseline.json) at `a7081cf` using Rust Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Two Rust cases used a 41-column terminal, below the existing 48-column minimum. [Revision two](../../phase95g14/revision_jump.py) changed only those widths to 49. It preserved all 21 unaffected outcomes and generated 16 fresh reserved cases. The first reserved set was never scored. Both Rust builds agreed twice on each baseline. The comparator rejected 15 corrupt observations and a separate guest mutation replacing the selection start with the full range start.

Two independent readers challenged draft `270bce7` and reproduced each other’s findings. The coordinator tested the delayed and malformed responses separately. See the [mode and resize probes](../../phase95g14/review_jump.py), [message relay](../../phase95g14/peer_jump.py) and [live tests](../../phase95g14/live_jump.py).

| Finding | Observation | Outcome |
| --- | --- | --- |
| Ownership review | A delayed reply jumped from 4:13 to 2:12 behind the resize prompt. An incomplete mouse report could finish in a different view. | Invalidate presses before polling under the prompt. Drain a stale report through its final byte. Test both short and narrow windows. |
| Behavior review | After an Insert-mode click and Escape, K1 landed one column left of Red. A standalone count or pending delete blocked a press. | Preserve the Insert entry position. A count clears on press. The verified pending delete remains active. The `g` prefix still blocks a jump. |
| Coordinator | A substituted ID for another real symbol let a click on **Box** reach **free** on line 9. Swapping the label or using another declaration with the same name also worked. | Recheck every symbol in the displayed chain against independently ranked ranges, IDs and names. All three forged presses now leave the cursor at 4:13. |
| Architecture check | A companion namespace in the UI layer failed its ownership rule. | Share a pure layout function and keep the click decision under the bar owner. The existing rule passed unchanged. |
| Inherited Vim gap | Before a press, Rust entered Visual with `v` and Visual Line with `V`. K1 remained in Normal mode in both G.13 and G.14. | Preserve separate pre-press expectations. The final cursor and mode agree. Implementing Vim Visual operations remains open. |

## Verification

Candidate `4f73fc144bd017f9c19de837622948e55c3d1eb9` passed the G.14 checks. See [run 20](../../migration/phase95/runs/20.md), the [contract](../../phase95g14/contract.md), [protocol](../../phase95g14/abi.md) and [commands](../../migration/README.md#phase-95g14-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | All 511 input files matched Git. Each of four builds passed 23 visible and 16 reserved cases. All 156 comparisons passed with no skips. |
| [Additional comparisons](regressions.json) | 33 per profile on both originals and all four K1 builds. Includes wide and combining characters, clipped symbols, icon overrides, flat symbols, repeated jumps and Insert mode. |
| [Review outcomes](review.json) | 11 mode and repeated-click checks per Rust profile. K1 also exercises three fragmented reports across its resize prompt for 14 checks per build. |
| [Live checks](live.json) | 93 per build and again on the installed pair. Includes delayed, denied, forged and stale replies, grant combinations, dirty buffers, undo, switching, reload and the demo. |
| [Worker](channel.json) | Each worker matched two exact destinations and one declined action, and rejected 17 invalid requests or results. |
| [Terminal modes](terminal.json) | Four direct PTY checks per build. Without the navigation grant, the editor did not enable mouse tracking. With the grant it enabled modes 1000 and 1006 and restored them on exit and SIGTERM. |
| [Health](health.json) | 19 CLI checks, 11 guard checks and eight terminal checks per editor. Both version flags reported G.14. An offline clean build also passed. |
| [Earlier suites](earlier.json) | Rust baseline, history, keyboard, grid, files, language services and all earlier plugin batches through G.13. |
| [Timing](motion.json) | Ordinary cursor p95 0.314 ms with 320 ordered callbacks. With interactive breadcrumbs, cursor p95 0.371 ms and matching bar p95 2.994 ms. Press to destination cursor p95 1.498 ms. |

Each motion workload ran 320 keys at 60 Hz and excluded 20 warmups. Both passed the 16 ms cursor limit. The separate press test waited for a complete bar before each click and measured 100 jumps after 20 warmups. The [CPU sample](cpu.json) recorded 59% and 55% idle before the run and 44–58% idle during measurement.

Debug, release and K1 sanitizer builds each passed 74 static and 329 runtime tests. Clang ASan instrumented 1,118 K1 functions and the native port. Both worker profiles passed 58 tests each. Both text bridge profiles passed four tests each. The [macOS leak check](leaks.py) exercised clicks, six reloads, unloading and terminal restoration with zero leaked bytes.

## Rapid resize observation

The first ASan live pass sampled a blank status row after resizing from 80 to 51 to 79 columns. The top row already matched the expected text. One of 15 follow-up runs showed a [partial frame](resize.json) at 180 ms, then recovered without a key. All 15 clicks landed on **Box** at 2:12. A second fixed-time check also captured an incomplete update. In a separate set of 24 runs per binary, three release and one ASan sample were incomplete. The correct row was visible by the follow-up checks at 0.38–0.41 seconds. This leaves a risk of timing sensitivity in the fixed-delay test.

The [supplementary check](resize.py) waits for the status row at the final width. All 15 runs passed. [Direct terminal checks](frame.py) observed 30 complete frames each on release and ASan with the expected symbol and cursor. The unchanged 93-case live suite passed on all four builds on rerun. No frozen expectation was replaced.

## Limits and rollback

- **Scope.** One visible pane, one explicit owner and the active file under the root. The terminal needs SGR mouse support and at least 48 columns by 10 rows. The permission enables reporting for the terminal session. General mouse editing and navigation to a different path remain out of scope. Only a local fixture server was tested.
- **Known differences.** Expired actions are denied even when a fallback trail remains visible. Vim Visual modes remain unsupported. The pending operator checks cover `d`, with other unverified prefixes blocked. Earlier differences in Save As presentation, reload cursor position and wrapped indentation remain documented. The wrapped-center case still showed 12 guides in Rust and 22 in K1.
- **Milestone.** [Nine workflows](inventory.json) run within their tested limits. Agent, Git, neotree and project search remain blocked. Both Rust profiles passed 39 bundled tests. [Unprivileged diagnostics](diagnostics.json) remain separate from granted behavior. Of 258 API entries, 143 have partial evidence and 115 remain open. [Phase 9.5](../../ROADMAP.md#phase-95-acceptance) remains in progress.
- **Rollback.** Omit `--grant-breadcrumb-jumps` to keep the read-only trail. Restore the two saved G.13 binaries together or rebuild the editor and worker from `phase-9.5-g-13`. No user data conversion is needed.
