# Phase 9.5G.15 · File breadcrumbs in split panes

**Both panes can now display their own file trail.** Start the [temporary project](../../README.md#try-breadcrumbs-in-split-panes), enter `:vsplit docs/notes.md` and use Ctrl-W then `w` to change focus. Each pane clips its path to the available width. Closing either pane keeps the other file and its trail.

## Permission and ownership

- **Choose display only.** Add `--grant-split-breadcrumbs barbecue` alongside `--grant-breadcrumbs barbecue` for the same explicit startup script. This gives the plugin both visible windows’ cursor positions, revisions and projected paths. The split grant excludes symbol requests, mouse actions and document editing. It cannot be combined with breadcrumb symbol or jump grants. Earlier grants alone still hide the bar during splits.
- **Keep the two window identities.** [K1](../../src/plugins/breadcrumbs.k1) sends the current window and its sibling to [the worker](../../native/plugins/src/breadcrumbs.rs). They may show the same buffer at different positions. Paths are relative to the workspace root, with only the basename in these projections for outside files. Other ordinary notifications retain their earlier metadata.
- **Publish a pair.** [Red’s original plugin](../../reference/plugins/barbecue.lua) renders each window by stable ID. The worker keeps at most two trails and withholds an incomplete pair. K1 checks both identities, revisions and layout against the current view. It copies both trails into one arena before releasing the old contents. A focus change can exchange the two trails without reallocating them.
- **Reserve space.** [Window bounds](../../src/window.k1) reserve one row per trail, even for an empty label. [Rendering](../../src/ui/breadcrumbs.k1) uses only the cells in each pane. At 80×24, vertical panes each have 21 content rows. Horizontal panes have 9 rows above the divider and 10 below it. Active inlay requests use the same bounds. Unloading removes both headers.

## Review and repairs

The previous checkpoint was `phase-9.5-g-14` at `2148cf4`. Rust Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice in both profiles on the [baseline](../../phase95g15/baseline.json) frozen at `b7bb064`. Before freezing, the coordinator fitted long split commands to the prompt and measured Unicode status widths in display cells. The comparator rejected 16 corrupt observations and a separate plugin mutation that changed the filename.

Two independent readers challenged draft `346d060` and verified each other’s findings. The [review suite](../../phase95g15/review_panes.py) covers both issues. Both also occurred without split bars in G.14. The new header reduces the content height, exposing the short-pane difference in a taller terminal.

| Finding | Reproduction | Result |
| --- | --- | --- |
| Behavior review | In a horizontal split, resize to 80×17 and press `15j`. Both editors reported 16:1. The draft displayed lines 14–19 and Rust displayed 13–18. | Apply the terminal’s extra bounds checks in order for overlapping margins. The same focus and motion sequence now shows the same rows for both editors. |
| Ownership review | In a horizontal split, press `j`, run `:bp`, focus the first pane and run `:bn`. The hidden file returned at 1:1 instead of 2:1. | Store the last departure on the buffer. Preserve each visible pane’s independent position when changing focus. |
| Save As | Save a file under a new name with one or both panes displaying it. | The pilot shows the new name immediately. Red can retain the old name when symbol rendering is deferred without a provider. With `show_symbols=false` both update immediately. The tests retain these separate expectations. |

## Verification

The final candidate is `e649ebea8b08a17c88982d5ae2763e9a43a99ed6`. See [run 21](../../migration/phase95/runs/21.md), the [contract](../../phase95g15/contract.md), [protocol](../../phase95g15/abi.md) and [commands](../../migration/README.md#phase-95g15-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | All 527 inputs matched the candidate. Each of four builds matched 24 visible and 16 reserved cases. All 160 comparisons passed with no skips. |
| [Additional comparisons](regressions.json) | 37 per profile against both originals. Includes clipping, repeated splits, shared-buffer edits, close order, styles, minimum size, focus and cursor positions. |
| [Review outcomes](review.json) | 46 per profile. The 12 Save As checks record the expected filename for each implementation. The other 34 compare complete observations against Red. |
| [Live checks](live.json) | 75 per editor build, repeated on the installed pair. Exercises expired callbacks, worker loss, partial replies, shared files, reload, unloading, theme changes and active inlay ranges. |
| [Worker protocol](channel.json) | Both workers checked shared and distinct views, activation during a split, focus, close, blank and disabled labels, and 11 invalid grants or projections. |
| [Health](health.json) | 19 CLI checks, 11 guards and eight direct terminal checks per editor. Both version flags reported G.15. The clean offline build passed. |
| [Earlier suites](earlier.json) | Rust baseline, history, keyboard input, rendering, file handling, language services and plugin batches through G.14. |
| [Timing](motion.json) | Ordinary cursor p95 0.376 ms with 320 ordered callbacks. With trails in two panes, cursor p95 0.502 ms. Both workloads ran 320 keys at 60 Hz and excluded 20 warmups. |

Debug, release and K1 sanitizer builds each passed 75 static checks and 339 runtime tests. Clang ASan instrumented 1,137 K1 functions and the native port. Both worker profiles passed 60 tests each. Both text bridge profiles passed four tests each. The [macOS leak check](leaks.py) exercised six rounds of splitting, reloading and closing, followed by unloading. The editor restored terminal settings and reported zero leaked bytes.

The [CPU samples](cpu.json) showed 67% and 63% idle before measurement and 27–48% during it. Both cursor workloads met the 16 ms limit. All 98 earlier regression scripts completed with the existing wrapped-center difference recorded.

## Timing of the second header

The first review run stopped during the comparison between the two Rust profiles, before evaluating K1 on those cases. In `vsplit-return`, Rust debug showed the second pane’s first document line where Rust release already showed the breadcrumb. Every later frame agreed. The [first observations](arrival.json) include both frames. The [arrival probe](arrival.py) repeated this split six times per Rust build. Two debug runs exposed the intermediate frame before the correct pair appeared without another input. All 12 reached both headers. The review suite passed on an unchanged rerun. The original tmux check can still sample an intermediate frame on a busy machine.

## Limits and rollback

- **Scope.** This batch supports file trails in two Vim panes. The split grant does not enable symbol ancestry, cross-pane jumps or general mouse handling. K1 still requires a terminal at least 48 columns by 10 rows. Only temporary projects and local providers were used.
- **Differences.** The Save As policy above, status basename, earlier lack of Vim Visual modes and the G.5 wrapped-center difference remain documented. The latter still displays 12 guides in Rust and 22 in K1.
- **Compatibility.** [Nine of 13 bundled workflows](inventory.json) work within their tested limits. Agent, Git, neotree and project search remain blocked. [Unprivileged startup diagnostics](diagnostics.json) are separate from authorized terminal runs. Both Rust profiles passed 39 bundled tests. The register still has 143 partial and 115 open entries. [Phase 9.5](../../ROADMAP.md#phase-95-acceptance) remains open.
- **Rollback.** Omit the split grant to return to single-pane trails. Restore the saved G.14 executable pair together or rebuild both binaries from `phase-9.5-g-14`. No user data conversion is required.
