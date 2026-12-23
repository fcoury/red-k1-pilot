# Phase 9.5G.20 · Open a project result in a split

**Ctrl-S opens a match below the source. Ctrl-V opens it on the right.** The [demo](../../README.md#open-a-result-in-a-split) runs the original Red plugin in a temporary Rust project. The new pane gets focus. Switch with Ctrl-W then `w`. Enter keeps opening the result in the current pane.

## Permission and ownership

1. **Bind the shortcuts.** [Startup](../../src/main.k1) requires the same explicit Lua owner and command for `--grant-project-search`, `--grant-project-open` and `--grant-project-split`. The [dialog](../../src/plugins/dialog-host.k1) validates the two action names, keys, labels and order. Search-only and current-pane grants retain their earlier behavior.
2. **Freeze the selection.** The [picker](../../src/plugins/project-open.k1) records the direction alongside the index of the marked, completed result. Partial results remain previews. The [worker](../../native/plugins/src/project_search.lua) checks the handle, sequence, request, index and row ID. It calls [the unchanged action](../../reference/plugins/project_search.lua#L235) with its private copy of the item. Both sides require the proposed direction to match the shortcut.
3. **Stage the destination.** K1 checks the current worker and grant, then checks the layout. The [G.19 file checks](../phase-9.5-g-19/README.md#permission-and-ownership) verify the saved bytes and identity again. The editor translates a UTF-8 byte column to a grapheme position. It can reuse a matching clean buffer, create a separate view of the current document or build an editor from the verified bytes.
4. **Publish once.** The staged destination owns any new editor until the history update succeeds. Failure releases it. The [workspace](../../src/cli/workspace.k1) owns the buffer and pane changes. [Cursor placement](../../src/plugins/queries.k1) fits the destination. An unsaved source keeps its text and undo history.
5. **Handle cancellation.** Escape or Ctrl-C during a pending choice cancels it. Late replies, a different result, an invalid direction, a rejected target, a storage conflict or a terminal below the minimum cannot commit a selection. An existing pair of panes produces `Already split`.

## Review and repairs

G.19 was already checkpointed at `89c70f9`. Debug and release Red at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on 24 visible and 16 reserved journeys. The [baseline](../../phase95g20/baseline.json) at `7abf6a0` detected 19 altered observations and a guest that reversed the horizontal action. Two independent readers compared draft `999be46` against Red. Both reproduced the source scroll and item ownership problems.

| Finding | Reproduction | Repair |
| --- | --- | --- |
| Source scroll | At 80×24, move 16 lines down and open a different file below. K1 immediately showed lines 11–20 in the source. Rust kept lines 1–10 until focus returned. A long line showed the same problem on the horizontal axis. Ordinary named splits inherited this difference. | Keep the pre-split source view. Recalculate skipped display rows for a narrower wrapped pane. Fit its cursor on focus. |
| Page stride | With eight matches at 80×24, PageDown then Ctrl-V opened row 8. Rust opened row 7. Ctrl-D also differed. | Reserve space for actions before dividing the picker between results and preview. |
| Short panes | On a 48×10 terminal, a match on line 15 initially showed lines 12–15 below and 15–18 after cycling focus. Rust showed those views in reverse order. | Apply the second bounds check for a new pane where the scroll margins overlap. |
| Callback ownership | Lua could change a label or nested column in the retained result. Adding a spurious row at index zero could make the worker accept it. K1 still rejected the altered proposal. | Keep a separate copy before invoking the completion callback. Test the original label, location and index on selection. |
| Size limit | A 500-row transcript above 1 MiB exposed the ordinary 512 KiB dialog copy limit during preflight. | Allow the existing 2 MiB budget for up to 500 project results during a live project picker. Test the final row in both worker profiles and an actual dense result in every editor. |

The first round fixed the four reader findings. The second fixed the result budget before scoring. The [review suite](../../phase95g20/review_split.py) also checks closing and reopening panes, undo and query order. The [boundary checks](boundaries.py) reject seven invalid grant combinations, a redirected search root and a partial UTF-8 scalar, then exercise valid retries.

## Verification

The coordinator froze candidate `a8f53ef955e1a8953b793468ed741a9bddcfbebd` before reserved scoring. See [run 26](../../migration/phase95/runs/26.md), the [contract](../../phase95g20/contract.md), [protocol](../../phase95g20/abi.md) and [reproduction steps](../../migration/README.md#phase-95g20-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | 619 input hashes matched Git. Each native build passed 24 public and 16 reserved comparisons. All 160 passed without skips. |
| [Additional comparisons](regressions.json) | 32 per Rust profile and K1 build, including multibyte prefixes, query replacement, row selection and buffer reuse. |
| [Review cases](review.json) | 19 per Rust profile and K1 build. |
| [Live checks](live.json) | 98 per editor build and again on the installed pair. These cover delayed replies, direction changes, guest loss, dismissal, private files and refusal of a third pane. |
| [Worker channel](channel.json) | Both worker profiles passed the three actions, cancellation, row isolation, a dense result and 28 immediate rejections. |
| [Direct terminal](terminal.json) | All four builds restored the terminal after both shortcuts, a refined query and interruption during idle and busy search. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards and eight direct terminal checks per build. A separate clean offline build passed. |
| [Earlier suites](earlier.json) | Original Red baseline, history, keyboard, rendering, files, language services and earlier plugin batches through G.19. |
| [Latency](motion.json) | Cursor p95 4.021 ms, query echo p95 3.211 ms, Ctrl-S p95 7.036 ms and Ctrl-V p95 3.564 ms. The demo returned its final count in 113.7 ms including the 100 ms delay. |

The cursor test delivered 320 ordered callbacks. The query test measured 120 visible edits. Both used 60 Hz with 20 warmups. The 16 ms limit applies to ordinary cursor movement. The shortcut test alternated directions over 25 openings each and excluded the first five per direction. The [CPU samples](cpu.json) showed 16% and 25% idle time before measurement and 0–22% during it. Treat shortcut times as observations on a busy Mac.

Debug, release and K1 sanitizer builds each passed 81 static and 384 runtime tests. Clang ASan instrumented 1,212 K1 functions and the native port. Both worker profiles passed 68 tests and both text bridge profiles passed five. The [macOS leak check](leaks.py) alternated six split, close and plugin reload cycles, restored terminal settings and reported zero leaked bytes.

## Earlier suite retries

I reran the original scripts with their original inputs, comparisons and timeouts. Several early terminal captures differed while suites were running concurrently. A three-second CPU sample during the run showed no idle capacity. The load is a possible contributor. No expected results changed.

| Check | First observations and follow-up |
| --- | --- |
| Phase 8 | The input guard detected the worker edit during the initial comparison. Rebuilt both profiles, repeated Phase 9 assembly and reran Phase 8 from the same native builds. The new receipts passed. Rustfmt also flagged the worker edit during the bridge checks. Cargo formatting and the final Rustfmt check passed. |
| G.5 | Rust debug captured a screen before the jump in `wrapped-jump`. Repeats differed at `wrapped-motion` (1:1 versus 19:1) and `wrapped-jump`. I limited the Python executor to one independent terminal at a time for that script. All 19 comparisons per K1 build passed. The separate wrapped-center probe still records 12 guides in Rust and 22 in K1. |
| G.7 | An original Rust picker frame lacked the marked row or count. The rerun matched all 55 additional terminal cases per build, plus error and edge probes. |
| G.9 | The sanitizer run observed an unexpected second query. Three isolated runs each of Backspace, clear and repeat all passed. The full 60 live cases per mode then passed. A separate Rust run captured an unsettled picker. Both original profiles and all four K1 builds then agreed on 24 additional cases and the stale-reply checks. |
| G.10 | The first Rust run timed out waiting for the reference count. The full 24 extra cases, cancellation and retry passed in both Rust profiles and all four K1 builds. |
| G.13 | A debug check observed a refresh earlier than its 90 ms minimum. Eight focused checks measured 138–146 ms. The full live, review and additional suites then passed. |
| G.15 | Rust debug observed `split-shared` before the divider appeared. Six focused Rust repeats agreed. All 46 review outcomes per profile passed. A separate `split-eof` comparison showed a one-line scroll difference between Rust profiles. All 37 extra cases passed per profile on rerun. |
| G.17 | Two initial Rust debug runs timed out waiting for the quit prompt. All 30 cases passed individually. Both Rust profiles then passed 30 and each K1 build passed 34 in the full review. All 56 additional click comparisons also passed per profile. |

## Limits and rollback

- **Scope.** K1 supports two Vim panes. Rust can open a third one. Use `:close` before requesting another split. Filter controls, history recall, panel export and restoration remain separate work.
- **Trust.** Use trusted scripts. The plugin worker runs as a separate process without an OS sandbox. The [G.18 scan limits](../phase-9.5-g-18/README.md#limits-and-rollback) still apply. This build targets Apple Silicon macOS.
- **History.** K1 records only a successful, validated choice. Persistent history requires `--plugin-state` and can include sensitive search text. The [inherited byte-offset panic](../phase-9.5-g-19/README.md#review-and-repairs) remains outside the matched totals. K1 rejects that choice without recording it.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) run within their tested scope. Agent, Git and neotree remain blocked. Both original profiles passed 39 shipped tests each. [Ungranted diagnostics](diagnostics.json) remain separate. The 258-entry register has 145 partial and 113 open entries. The G.5 wrapped-center guide difference and the debug picker’s timeout risk under heavy load remain.
- **Rollback.** Remove `--grant-project-split` for current-pane navigation. To return to G.19, restore both saved executables or rebuild the editor and worker from `phase-9.5-g-19`. The storage format is unchanged.
