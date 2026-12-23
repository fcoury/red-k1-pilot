# Phase 9.5G.17 · Clickable symbol breadcrumbs in split panes

**Click a symbol above either pane to focus that pane and jump to the symbol’s name.** The [two-file demo](../../README.md#click-a-symbol-in-either-pane) starts a temporary project. Press `11G`, enter `:split src/palette.rs` and press `7G`. Click **Brush** in the upper bar and **Color** below. Each name starts at line 4, column 10 in its own document. Clicking the filename just changes focus.

## Permission and ownership

1. **Enable navigation.** [Startup](../../src/main.k1) accepts `--grant-split-jumps OWNER` alongside the three [split symbol grants](../../src/cli/README.md#clickable-split-symbols) for the same explicit Lua script. The previous three grants alone keep both trails read-only. The new option cannot expand the document list or authorize edits, saves, splits or opening paths.
2. **Find the pane.** [K1](../../src/window.k1) maps a terminal cell to the header and a local column. [The workspace](../../src/cli/workspace.k1) focuses the clicked view before dispatch. A divider, document row or status cell has no bar action. The hit test uses the same clipped segments as the renderer.
3. **Resolve the action.** [K1](../../src/plugins/breadcrumb-jumps.k1) checks the displayed labels, symbol IDs and ordered ancestors against its own outline and cursor. The [worker](../../native/plugins/src/breadcrumbs.rs) checks the published pair of window snapshots and authorized buffers. It permits a focus swap and dispatches only the clicked ID to the original [barbecue plugin](../../reference/plugins/barbecue.lua).
4. **Recheck on return.** The plugin host keeps a checked outline for each document until replacement, edit or owner loss. The queued action retains a cell and identities without borrowing the trail or outline. Before sending and on reply, K1 resolves the cell again. It accepts only the exact authorized path and UTF-16 selection start for that symbol. It ignores an expired action and rejects a substituted destination.

## Review and repairs

G.16 ended at `46bb233`. Both debug and release Rust programs at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on the [baseline](../../phase95g17/baseline.json) frozen at `eade320`. The comparator rejected 16 altered observations and a modified guest that used the declaration range instead of the name’s selection range. Two readers independently tested draft `072b37c`. The [terminal cases](../../phase95g17/review_press.py) and [editor tests](../../src/plugins/split-jump-tests.k1) preserve the reproductions.

| Finding | Reproduction | Result after one repair round |
| --- | --- | --- |
| Both readers found the wrong undo cursor. The behavior reader isolated the transaction boundary. | Enter Insert, click **Pen** in a different file and type two characters. The draft undid both at the old position, 4:13. Clicking a second symbol before typing also exposed the flaw. | Each input in the destination starts its undo record at the typing position. Two undo steps return to the clicked name. A shared buffer keeps its original transaction. |
| The ownership reader found text loss. The behavior reader confirmed it. | In two views of the same file, press `A`, Enter, click the other filename, then Escape. The draft erased `work();` on the clicked line. A counted insertion could also repeat there. | The editor checks the marked row for untouched whitespace. Only the ordinary editor update path can remove it. An admitted press ends pending counted repetition. |
| The behavior reader found different Insert and Normal end positions. | Press `A`, click across, then return while inserting. In a shared view, typing put `Z` inside `{}`. After Escape in another file the original cursor could remain past the line end. | Insert permits the position after the last grapheme. Normal mode clamps it on return. Escape compares against the original Insert entry even after multiple clicks. |

The readers challenged the proposed fixes. Rebasing undo at the first jump still failed on a second click. A pending `d` followed by a cross-file click and `w` could delete in the other file in Rust. K1 ignores that click, matching a plain `dw` in the source. A fresh outline restored the expected shared-buffer jump after an edit. An old trail alone never authorizes it.

## Verification

Candidate `3c73c3e29c7918b7bff9c8806400460feb0b8f15` uses [fresh reserved cases](../../phase95g17/baseline-v2.json). The earlier snapshot `231ca11` matched its original cohort, then a separate inventory check clicked the first pane but expected the second file. Both Rust profiles confirmed that the upper press targets **paint.rs** and the lower press targets **scale.rs**. The corrected inventory checks both directions. Only the inventory test, test adapters and new commitments changed. The public traces, editor and worker stayed byte-identical. See [run 23](../../migration/phase95/runs/23.md), [contract](../../phase95g17/contract.md), [protocol](../../phase95g17/abi.md) and [commands](../../migration/README.md#phase-95g17-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | All 566 inputs matched Git. Each of four builds matched 30 public and 16 reserved cases, 184 total without skips. |
| [Additional comparisons](regressions.json) | 56 cases per Rust profile and K1 build, including edge and clipped cells, modifiers, wide and combining text and UTF-16 positions. |
| [Review cases](review.json) | 30 mode and history checks per Rust profile. Each K1 build also ran four safety cases, 34 total per build. |
| [Live checks](live.json) | 111 per K1 build and again on the installed pair. Includes denied claims, wrong replies, changed documents, rapid input, close, resize, reload and loss of the worker. |
| [Worker protocol](channel.json) | Each worker accepted six exact selections and rejected 34 actions or grants. |
| [Terminal state](terminal.json) | Each editor ran without plugins, with read-only bars and with navigation on normal exit and SIGTERM. Only authorized navigation enabled mouse tracking. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards and eight direct terminal checks per build. Both version flags report G.17. A clean offline build passed. |
| [Earlier suites](earlier.json) | Rust baseline, history, keyboard, rendering, files, language services and plugin batches through G.16. |
| [Responsiveness](motion.json) | Cursor p95 was 0.736 ms with the ordinary workload and 0.698 ms with a split and shared outline. The label followed in 3.244 ms from input. Alternating clicks took 14.622 ms to reach the destination at p95. |

Both motion runs measured 320 keys at 60 Hz and dropped 20 warmups. Both met the 16 ms cursor limit. The ordinary run delivered 320 ordered callbacks. The 170-symbol split needed no further lookups. The click test used 120 presses and dropped 20 warmups. The [CPU samples](cpu.json) show 19% and 13% idle just before the run and 11–28% idle during it. The 16 ms limit applies to cursor movement. Bar and click timing are reported separately.

Debug, release and K1 sanitizer builds each passed 77 static and 359 runtime tests. Clang ASan instrumented 1,166 K1 functions and the native port. Both worker profiles passed 65 tests each and the text bridge passed four per profile. The [macOS leak check](leaks.py) clicked both panes, reloaded the plugin and closed a split six times, then unloaded the plugin. The editor restored the terminal and reported zero leaked bytes.

## Earlier suite retries

Three comparisons needed unchanged reruns. The original failures remain relevant to future runs.

- **G.5 wrapped movement.** Rust debug returned the opening frame after `50j` and the previous position after `130l`. Both profiles agreed after `2k`. Four additional runs per Rust profile reached 51:1, 51:131 and 49:131. The full comparison passed on retry. This timing issue is separate from the known wrapped-center guide difference.
- **G.15 split display.** In `split-hidden-b`, Rust debug sampled the first body row before the lower bar appeared. Rust release saw the header. All other frames matched. Three extra runs per Rust profile and the unchanged suite agreed.
- **G.8 large picker.** The debug editor returned `Plugin command failed` during a limit case under heavy load. In a separate probe, the 4,096-row case finished. The 4,097-row input stopped at 3,648 displayed items after 3.75 seconds from launch. The [batch processor](../../src/plugins/symbol-batch.k1) checks the existing three-second command budget. The unchanged 23-case suite passed in both Rust profiles and all four K1 builds after reducing concurrent work. The risk of exhausting that budget under CPU contention remains.

## Limits and rollback

- **Scope.** Two Vim panes and one trusted startup Lua script. Navigation is restricted to current symbols in eligible startup documents. The language server receives their visible text, including unsaved edits. The server executable itself must be trusted. All tests used disposable projects and local fixtures.
- **Intentional differences.** Rust could lose the undo entry for an edit in the source file when focus moved. K1 commits that edit so the user can undo it. Immediate typing can race an asynchronous jump in Rust. K1 focuses synchronously and drops the late action if the user has already edited. Pending deletion cannot cross into a different document. Stale labels after a failed refresh cannot navigate.
- **Inherited limits.** Vim Visual and Visual Line remain incomplete. K1 combines duplicate lookups, rejects redirected reloads and displays the new name immediately after Save As. The G.5 wrapped-center difference remains at 12 guides in Rust and 22 in K1.
- **Compatibility.** [Nine of 13 bundled workflows](inventory.json) work in their tested scope. Agent, Git, neotree and project search remain blocked. Both Rust profiles passed 39 shipped tests. [Diagnostics without grants](diagnostics.json) are separate from authorized terminal checks. The register has 143 partial and 115 open entries. [Phase 9.5](../../ROADMAP.md#phase-95-acceptance) remains in progress.
- **Rollback.** Omit `--grant-split-jumps` to restore read-only symbol trails. Omit `--lsp` if no server should receive text. To return to G.16, restore both saved binaries together or rebuild both from `phase-9.5-g-16`. No data conversion is needed.
