# Phase 9.5G.13 · Symbol breadcrumbs

**The K1 editor now shows the enclosing module, type and method above the active file.** In the [temporary project](../../README.md#try-symbol-breadcrumbs), press `7G` to see **canvas › Brush › stroke**. Press `11G` to move to **clear** or `17G` for **main**. Red’s original [barbecue.lua](../../reference/plugins/barbecue.lua) chooses the labels and icons.

## Ownership and scope

- **Permission.** The [two startup grants](../../src/cli/README.md#symbol-breadcrumb-permission) must name the same trusted Lua script. The original file-only grant never sends an outline request. Neither grant lets the script edit files or navigate. With no provider, the file trail remains available. Setting `show_symbols = false` suppresses requests.
- **Language server.** [K1](../../src/language/breadcrumbs.k1) checks the active file under the root, single pane, owner generation, revision and current request. It sends the two activation requests in order and cancels the older one. It reuses the [picker’s decoder](../../src/language/symbols.k1) and privately delivers the normalized outline. A departed file cannot receive late results even after switching back.
- **Cursor movement.** The guest caches outlines and selects candidates by line. The [worker](../../native/plugins/src/symbol_chain.lua) filters by file and sends K1 the ranges, depths and parent indices. [K1](../../src/plugins/symbol-chain.k1) picks the deepest half-open UTF-16 range. Ties favor the latest start, the earliest end and finally the last record. It walks containing parents once each and returns their indices outermost first. Lua receives the original records. Moving within the file requires no new outline.
- **Refresh and display.** The guest waits 120 ms after edits. Its last trail remains visible while an update is pending. An empty outline can reuse a previous nonempty chain. A new nonempty outline determines the active scope even if none of its entries contain the cursor. [The worker](../../native/plugins/src/breadcrumbs.rs) discards action data. [K1](../../src/plugins/breadcrumbs.k1) validates each segment before publication and emphasizes the innermost symbol.

## Review and repairs

The previous checkpoint is `phase-9.5-g-12` at `1a2f7ce`. Both original Red profiles at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on the [frozen comparisons](../../phase95g13/baseline.json). The coordinator committed the baseline at `918fbae` before translation. The comparator detected 15 altered observations and a separate guest mutation that replaced symbol names.

Two independent readers challenged draft `b736cb2`. The behavior review exercised UTF-16 boundaries, large and nested outlines, file changes and configuration. The ownership review checked pending work, saves, lifecycle and theme transitions. The coordinator reproduced the differences and added a cached-return test after the first repair. The [nine review cases](../../phase95g13/review_chain.py) run on both originals and all four K1 builds.

| Scenario | Observation | Change |
| --- | --- | --- |
| Resize during initialization | A layout update collapsed the two activation requests into one in the first implementation. | Keep both submissions and the original deadline. Redirect delivery to the newest matching callback. |
| Same-file save | The draft dropped the trail while a reply was pending or after an error. | Preserve the displayed identity on ordinary saves. On Save As, mark the private breadcrumb snapshot with `renamed` and retire that file’s old cache identity. Ordinary subscribers keep the same save payload. |
| Icon overrides | A quoted plugin name or spaces around dots prevented valid settings from loading. | Parse each component of the supported table name and test both spellings. |
| Light theme preview | The draft recolored a pending icon too soon. Tracking only the active view also missed a return to a cached outline. | Track the last successful delivery by plugin generation and file revision, including empty outlines. |

## Verification

The [first candidate](first/verified.json) at `744c1d2d9b023d18ab14cfd54a9eec300911e6fb` passed all 136 frozen comparisons. The installed binary still printed G.12. The generic CLI smoke test only checked for the word “Red”. The third repair changed one line of production code. The [scorer](../../phase95g13/verify_chain.py) now requires the exact G.13 string on both `--version` and `-V` in every build. The old binary failed that check.

The coordinator preserved [the first results](first/) and [locked a fresh cohort](../../phase95g13/baseline-v2.json) using [the unchanged Rust driver](../../phase95g13/revision_chain.py). Both Rust profiles agreed twice on the 16 new cases. The same 18 public observations and the original contract apply. The final candidate is `7c7fc59bc42f8d294a26c1c71a7b68a8746bd99f`. See [run 19](../../migration/phase95/runs/19.md), the [contract](../../phase95g13/contract.md), [protocol](../../phase95g13/abi.md) and [reproduction commands](../../migration/README.md#phase-95g13-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparison](verified.json) | All 490 input files matched Git. All 136 comparisons passed with zero skips. Each build matched 18 public and 16 reserved cases. |
| [Additional comparisons](regressions.json) | 37 per profile on both originals and all four K1 builds. Includes overlap, fallback, icons, Unicode, edit refresh and clipping. |
| [Review outcomes](review.json) | Nine checks per profile. The separate [Save As probe](save_as.py) records the known difference below. |
| [Live terminal](live.json) | 79 per build and again on the installed executables. Includes stale and malformed replies, permission failures, undo, worker loss, the symbol picker, inlay hints and the offline example. |
| [Worker protocol](channel.json) | Both profiles verified private callbacks, stale requests, malformed calls, parent lookup and a 4,096-entry candidate list. |
| [Health](health.json) | 19 CLI, 11 file and configuration, and eight direct terminal checks per build. Both version flags matched in all builds. A clean offline build also passed. |
| [Earlier suites](earlier.json) | Rust baseline, history, keys, rendering, files, language services and plugin batches through G.12. |
| [Motion](motion.json) | Ordinary cursor p95 0.564 ms with 320 ordered callbacks. Cursor p95 0.445 ms with symbols. The matching bar appeared within 3.165 ms at p95. Each test used 320 keys at 60 Hz and excluded 20 warmups. |

Debug, release and K1 sanitizer builds each passed 73 static checks and 317 runtime tests. Clang ASan instrumented 1,094 K1 functions and the native port. The worker passed 56 tests in each profile and the text bridge passed four in each. The [macOS leak check](leaks.py) moved among three symbols and reloaded six times before unloading. The editor restored terminal settings and reported zero leaked bytes.

The [CPU sample](cpu.json) showed 88% and 90% idle before measurement and 83–91% during it. The runs met the 16 ms cursor limit. The independent bar measurement waits for the corresponding symbol label on every key. The 170-symbol outline needed no further requests during motion. The earlier wrapped-center test still records 12 guides in Rust and 22 in K1. All 88 cumulative scripts finished successfully with that known difference recorded.

## Limits and rollback

- **Read-only scope.** One visible pane and one trusted, explicitly loaded owner. A split hides the bar. Window bar actions and simultaneous bars remain open. The outline is limited to 4,096 retained symbols. The byte budgets can reject large payloads earlier. The bar keeps the 512-segment and 64 KiB limits.
- **Save As.** When saving `src/paint.rs` as `lib/paint.rs`, Rust continued to show the old directory and method until the reply arrived. K1 immediately showed the new path and cleared the previous method. Both displayed the new method on receipt. This preserves the G.12 path rule.
- **Other differences.** A search preview can leave the old trail visible until cursor motion on both editors. The pilot can coalesce redundant layout requests and cancels older requests. The original sometimes requests an outline twice on a file switch. K1 uses the explicitly configured server across file extensions. Rust’s test configuration selects it for Rust files. K1’s basename status line, cursor reset on same-file reload and wrapped indentation difference remain open. Only local fixtures were exercised.
- **Compatibility.** [Nine of 13 workflows](inventory.json) work in their tested scope. Agent, Git, neotree and project search remain blocked. [Unprivileged startup diagnostics](diagnostics.json) are separate from authorized workflows. Both Rust profiles passed 39 bundled tests. Of 258 API entries, 142 have partial evidence and 116 remain open. The [full gate](../../ROADMAP.md#phase-95-acceptance) remains closed.
- **Rollback.** Remove `--grant-breadcrumb-symbols` to retain file breadcrumbs only. To restore the previous implementation, use the two saved G.12 binaries together or rebuild both from `phase-9.5-g-12`. No data conversion is required.
