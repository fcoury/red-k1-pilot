# Phase 9.5G.12 · File breadcrumbs

**Red’s original `barbecue.lua` now shows the current file and its directories above a single K1 pane.** Open the [three-file demo](../../README.md#try-file-breadcrumbs), use `:bn` and `:bp` to change files and resize the terminal to see the leading components disappear. Run `:plugin-unload barbecue` to give the top row back to the document.

## Ownership and scope

- **Startup.** A [separate grant](../../src/cli/README.md#breadcrumb-permission) binds one explicit Lua script to its source. K1 supplies path components relative to the workspace root, or just a basename for an outside file. The projection includes the active window and document IDs, revision, buffer index, cursor and theme. No document text, symbol lookup or edits are authorized by this grant.
- **Guest.** [The worker](../../native/plugins/src/breadcrumbs.rs) supplies the snapshot to the original configuration and window callbacks. It reports symbol lookup as unavailable for this bar. The plugin chooses directory and file labels, separators and icons. Registration permits the script's action subscription, but the pilot never sends actions.
- **Publication.** The [K1 owner](../../src/plugins/breadcrumbs.k1) checks the worker process, generation, window, document and reply before installing segments. Each new set replaces the old set atomically. Reloading the script preserves the old owner until its replacement registers successfully.
- **Geometry.** A published bar reserves one row in the [window manager](../../src/window.k1). On an 80 by 24 terminal the document has 21 rows with the bar and 22 without it. The cursor, scrolling, indentation guides and inlay hint ranges use those bounds. An empty list of segments still reserves the row. A closed bar releases it.
- **Rendering.** [The grid](../../src/ui/breadcrumbs.k1) measures whole strings, takes complete graphemes from each segment’s right edge, and styles the truncation marker like the first retained segment. K1 keeps the status line and prompt fixed.

## Review and repairs

G.11 ended at `459e147`. At `cfb3164`, the coordinator froze [20 public and 16 reserved journeys](../../phase95g12/baseline.json) on Rust Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Both Rust profiles agreed twice. The comparator rejected 13 altered observations and a separate guest mutation changing the displayed filename.

Two independent readers tested draft `8c120e3` against the original and tried to refute each other's reports. The coordinator reproduced the differences and integrated one repair round at `97709d284ffe2f3372eef0da8205a46965d402f4`. See the [review cases](../../phase95g12/review_bar.py) and the [worker tests](../../phase95g12/channel_bar.py).

| Case | What happened | Repair or decision |
| --- | --- | --- |
| Split and close | The first pane lost its cached bar when it survived. The second pane already worked. | Keep the two most recent trails by window ID, evict a closed window and restore only the matching path. |
| Near EOF | After `G`, `4k`, `:bn`, `:bp`, the cursor was correct at 41:1, but the visible lines were 24–44. | Preserve the incoming view until the matching trail restores the row. Both builds now show 25–45. |
| Reload during activation | `:e!` invalidated the pending reply. The bar stayed hidden until another key. | Republish cached content against a fresh reload event. Retain stale-reply rejection. |
| Save As | The original can keep the old path when symbol rendering is enabled without a provider. A draft workaround changed unrelated guest IDs. | Refresh the renamed document’s guest cache only. Keep K1’s original IDs on the wire. With symbols disabled both editors immediately show the new filename. |
| Theme preview | With `show_symbols=false`, the JS icon kept its dark color until acceptance. | Project the bundled color pair during the modal preview. Preserve the guest's default behavior when it defers symbol rendering. |
| Settings and depth | Valid spaced or quoted table names and eight-digit Unicode escapes did not work. A 257-component path was rejected even with directories hidden. | Parse those supported settings, bound input bytes and enforce the segment count on output. |
| Arabic lam-alef | Summing grapheme widths produced an extra ellipsis on an exact-width label. | Use Red’s whole-segment advance after clipping. Red can overwrite the second glyph in this particular sequence. The regression preserves that behavior and checks grid bounds. |

## Verification

See [run 18](../../migration/phase95/runs/18.md), the [comparison contract](../../phase95g12/contract.md), [protocol](../../phase95g12/abi.md) and [reproduction commands](../../migration/README.md#phase-95g12-checks).

| Evidence | Outcome |
| --- | --- |
| [Frozen comparison](verified.json) | All 467 inputs matched the candidate commit. All 144 comparisons passed with no skips. Each of four builds matched 20 visible and 16 reserved cases. |
| [Additional comparisons](regressions.json) | 36 per build against both originals, including Unicode, identical filenames, custom icons, scrolling, undo and narrow widths. |
| [Review outcomes](review.json) | 17 checks on both Rust builds and each editor build. The Save As test records each implementation's expected filename. |
| [Live checks](live.json) | 59 per build, repeated on the installed pair. Covered permission checks, malformed segments, stale replies, child loss, reload, resize, retained edits, both inlay launch orders and the temporary project. |
| [Worker transcript](channel.json) | Both profiles verified staged ownership, cached rendering, isolated rename identities, the 120 ms timer, disabled and empty settings, colors and invalid messages. |
| [Editor health](health.json) | 19 CLI checks, 11 file and configuration checks and eight direct terminal checks per build. An offline clean copy also passed. |
| [Cumulative checks](earlier.json) | The original baseline, transaction history, key input, rendering, files, language services and earlier plugin batches through G.11. |
| [Timing](motion.json) | Ordinary motion p95 0.312 ms with 320 ordered callbacks. Bar-enabled cursor p95 0.245 ms. Both workloads used 320 keys at 60 Hz and excluded 20 warmups. |

Debug, optimized and K1 sanitizer builds each passed 68 static and 304 runtime tests. Clang ASan instrumented 1,066 K1 functions and the native port. The two worker profiles passed 54 tests each and the two text bridge profiles passed four each. The [macOS leak check](leaks.py) switched files and reloaded six times before unloading. The editor restored terminal settings and reported zero leaked bytes.

Both cursor workloads met the 16 ms target. [CPU sampling](cpu.json) recorded 57% and 55% idle before measurement, and 47–66% idle during it. The [sampling script](quiet_check.py) runs the unchanged benchmark after other checks finish. The workloads differ, so the measured times do not establish a speedup.

The G.5 and G.6 worker checks used the [existing file-backed transcript replay](../phase-9.5-g-11/replay_channels.py). The document symbol tests used the G.8 positive replacement for the old 65-row rejection and the [complete-frame driver](../phase-9.5-g-8/terminal_v2.py). The G.5 wrapped jump still showed 12 guides in Rust and 22 in K1. That inherited check remains separate from the bar comparison.

## Limits and rollback

- **Bounded workflow.** The pilot shows one top bar when a single pane is visible. The bar hides during a split. Symbol ancestry, clicks and other actions, and simultaneous bars remain open. A bar supports at most 512 segments and 64 KiB of display text. Separator and marker settings allow 4,096 bytes each. Use trusted scripts. Other existing file and layout notifications can contain paths.
- **Known differences.** K1 uses the basename in the status line and does not reveal outside-root directories in the breadcrumb projection. The Save As difference is intentional. The earlier wrapped indentation and same-file cursor reload differences remain separate from the matching breadcrumb comparisons.
- **Coverage.** [Nine bundled workflows run](inventory.json). Agent, Git, neotree and project search remain blocked. [Unprivileged load diagnostics](diagnostics.json) are separate from authorized terminal checks. Both Rust profiles passed 39 bundled tests. Of 258 API entries, 141 have partial evidence and 117 remain open. The [full milestone](../../ROADMAP.md#phase-95-acceptance) still requires complete verification.
- **Rollback.** Omit the plugin and grant, or restore the two saved G.11 binaries together. Both can also be built from `phase-9.5-g-11`. No file conversion is needed.
