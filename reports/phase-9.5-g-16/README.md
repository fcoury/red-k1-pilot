# Phase 9.5G.16 · Read-only symbol breadcrumbs in split panes

**Each pane shows the symbols enclosing its own cursor.** In the [offline demo](../../README.md#follow-symbols-in-two-panes), press `11G`, enter `:split src/palette.rs` and press `7G`. The top trail ends at **Brush › clear** and the lower one at **Color › blend**. Ctrl-W then `w` moves focus while preserving both labels.

## Permission and ownership

1. **Authorize startup files.** Use the [new split symbol grant](../../src/cli/README.md#symbols-in-split-panes) with the G.15 file grants for the same startup Lua owner. In this mode only existing positional files under the configured root are eligible for the trusted server. A later open, scratch buffer or renamed destination cannot extend that list. Eligible visible documents share text, including unsaved edits, with the server. The guest receives normalized symbol records. The grant enables no clicks or edits.
2. **Track the views.** [K1](../../src/language/visible-documents.k1) keeps at most two different visible documents synchronized on one connection. Focus changes swap the active view of the document state without reopening the files. The document URI, version, previous text for incremental changes and diagnostics stay together. [Initialization](../../src/language/notifications.k1) preserves the order of changes, switches and saves.
3. **Match replies.** The [worker](../../native/plugins/src/breadcrumbs.rs) keeps the latest callback for each buffer. [The editor](../../src/language/split-symbols.k1) checks both requests before submitting either. Each document has its own request ID, lifetime and deadline. A reply for an inactive pane can remain valid. A result for a departed document, old version or retired owner cannot update the new view.
4. **Render both bars.** [The original Lua script](../../reference/plugins/barbecue.lua) looks up enclosing ranges at each cursor. Two views of the same file share one outline. [K1](../../src/plugins/breadcrumbs.k1) checks the displayed pair against both current windows and the authorized documents before publication. The existing file-only mode and single-pane grants keep their previous behavior.

## Review and repairs

The previous checkpoint was `phase-9.5-g-15` at `ce035c1`. Both original profiles at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on the [baseline](../../phase95g16/baseline.json) frozen at `b228ed2`. The coordinator observed two startup lookups, no new lookup for an already resolved shared buffer and four repeated lookups for a second file during one split. The comparison checks activation counts and the requested documents on split. K1 may combine duplicate lookups for the same revision. The comparator rejected 21 altered observations and an independent guest mutation replacing symbol names.

Two independent readers challenged draft `05f4fd5` and reproduced each other’s findings. The [review suite](../../phase95g16/review_scopes.py) preserves the input sequences.

| Finding | Reproduction | Repair or decision |
| --- | --- | --- |
| Ownership review | Replace the parent of a previously opened file with a link to another temporary directory and reload. Both originals and the draft sent the outside text under the old URI. | The new mode rejects redirected reads at the descriptor boundary and keeps the existing buffer. Legitimate startup aliases are resolved before opening. The [path probe](paths.py) checks normal access and three levels of symlink replacement with native flags and with the fallback forced on this Mac. |
| Ownership review | Move quickly with `2j9l` and repeated `jjjkkk`, then immediately close or switch. The stale cursor notification retired the bar worker. | Bind the cursor event to its original file and window. Skip obsolete deliveries only for the bar listener. Other event subscribers retain their normal order. |
| Behavior review | Reload a shared file with one cursor inside `draw` and one inside `free`. The draft reset both to the first line. | When bytes match, retain the two cursor positions and request a fresh outline. The former G.15 behavior remains outside the new grant. |
| Failed refresh | Delete the current method and return a provider error. Both editors keep the old label even if the cursor moves. | File-only fallback applies to an initial failure. The guest preserves the previous trail on a failed refresh. It can be stale until a successful refresh. |

## Verification

Candidate `4df640b489589fa5d983592d97cf0c08bdc411f7` was frozen before reserved scoring. See [run 22](../../migration/phase95/runs/22.md), the [contract](../../phase95g16/contract.md), [protocol](../../phase95g16/abi.md) and [commands](../../migration/README.md#phase-95g16-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | All 547 inputs matched Git. All 160 comparisons passed without skips. Each build matched 24 public and 16 reserved cases. |
| [Additional comparisons](regressions.json) | 39 per profile on both originals and all four K1 builds. Includes both reply orders, shared and distinct views, names containing colons, clipping, UTF-16 boundaries and repeated focus. |
| [Review cases](review.json) | 17 per Rust profile. Each K1 build also ran 17 permission and transport checks for 34 outcomes. Includes queued edits during initialization, save text, redirects, rapid close, reload and shutdown. |
| [Live checks](live.json) | 93 per K1 build and again on the installed pair. Includes denied files, crossed callbacks, stale edits, empty results, malformed ranges, timeouts, worker loss and the two-file demo. |
| [Worker protocol](channel.json) | Both profiles passed out-of-order deliveries, shared views, denied projections, error handling and replay checks. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards and eight direct terminal checks per build. Both version flags reported G.16. A clean offline build passed. |
| [Earlier suites](earlier.json) | Rust baseline, history, keyboard, grid, files, language services and earlier plugin batches through G.15. |
| [Timing](motion.json) | Cursor p95 0.359 ms for the ordinary workload with 320 ordered callbacks and 0.435 ms with two cursors on a shared outline. The corresponding label appeared in 2.847 ms at p95. |

Each workload ran 320 keys at 60 Hz and excluded 20 warmups. Both met the 16 ms cursor limit. The 170-symbol shared outline needed no further lookups during motion. The [CPU samples](cpu.json) showed 58% and 59% idle before measurement and 55–67% idle during it. All 103 earlier regression scripts completed, including the unchanged G.5 rerun described below.

Debug, release and K1 sanitizer builds each passed 76 static checks and 348 runtime tests. Clang ASan instrumented 1,158 K1 functions and the native port. The two worker profiles passed 64 tests each and the text bridge passed four per profile. The [macOS leak check](leaks.py) opened, reloaded and closed panes six times before unloading the plugin. The editor restored the terminal and reported zero leaked bytes.

## Earlier wrapped-line check

In G.5’s [wrapped-jump case](wrapped-jump.json), the first Rust debug sample after `50j` was identical to the opening frame. Rust release had already reached 51:1. The following two frames agreed completely. The comparator stopped before K1 ran that test. Six additional trials per Rust profile all reached 51:1. The unchanged suite then passed on both originals and all four editor builds. This timing-sensitive observation is separate from the known wrapped-center guide count difference.

## Limits and rollback

- **Scope.** Two visible Vim panes, one trusted startup Lua script and a local fixture provider. This batch does not add mouse actions to split bars. Use only a trusted language server. The startup file list controls the documents the editor sends. It does not sandbox the server executable itself.
- **Known differences.** The pilot rejects redirected reloads and coalesces redundant requests. After Save As it shows the new file name immediately. The previous Vim Visual mode gap and the G.5 wrapped-center difference of 12 guides in Rust and 22 in K1 remain open. Only macOS was used to exercise the fallback path walk.
- **Compatibility.** [Nine of 13 bundled workflows](inventory.json) work in their tested scope. Agent, Git, neotree and project search remain blocked. Both original profiles passed 39 shipped tests. [Unprivileged diagnostics](diagnostics.json) are separate from authorized terminal checks. Of 258 host entries, 143 have partial evidence and 115 remain open. [Phase 9.5](../../ROADMAP.md#phase-95-acceptance) remains in progress.
- **Rollback.** Omit `--grant-split-symbols` to keep file trails alone. Also omit `--lsp` if no server should receive text. Restore both saved G.15 programs together or rebuild them from `phase-9.5-g-15`. No data conversion is needed.
