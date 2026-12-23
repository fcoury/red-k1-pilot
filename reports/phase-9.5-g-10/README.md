# Phase 9.5G.10 · Find references

**Red's original `:LspReferences` command now finds uses across authorized startup files in K1.** In the [offline example](../../README.md#find-references), press `w` on the first line and run `:LspReferences`. Enter `geometry`, press Down, then Enter. The editor opens the call on line 4, column 18 of `geometry.rs`.

## How a lookup works

- **Request.** The [startup grant](../../src/cli/README.md#reference-permission) names one Lua command. The [host](../../src/plugins/workspace-symbols.k1) captures the active document, cursor position in UTF-16 units, plugin generation and revisions of the eligible buffers. It requests declarations as well as uses from the local server.
- **Wait.** The [language client](../../src/language/progress.k1) tracks up to 32 active tokens. It waits for the last one to finish. When a small response has no other locations or the server times out during indexing, the [request loop](../../src/plugins/workspace-symbol-timers.k1) retries with a fresh request ID. Escape cancels a wait or an outstanding request.
- **Filter.** [K1](../../src/plugins/workspace-symbol-results.k1) matches exact authorized URIs and validates range endpoints before passing relative paths and ranges to [Lua](../../native/plugins/src/workspace_symbols.lua). The unchanged plugin excludes any range spanning the current line of the same file, including the end line. Column overlap makes no difference.
- **Choose.** For up to 64 records, the guest warns when nothing remains and jumps directly to a single remaining location. For larger results it processes 64 records per timer tick and keeps the picker open even when only one row survives. Typing filters locally. Alt-P or F4 toggles the preview.
- **Jump.** [K1 checks the guest decision](../../src/plugins/references.k1) against the normalized locations before accepting an automatic jump. Both automatic jumps and explicit choices use the same one-use target check. The editor navigates the existing buffer, preserving unsaved text. A server response cannot cause the editor to open an arbitrary file.

## Review and repairs

The previous checkpoint was `cb255a7`. At `2b20d50` the team froze a [Rust baseline](../../phase95g10/baseline.json) for Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Debug and release agreed twice. Fourteen altered observations and an altered copy of the guest that stopped excluding the current line were detected. The original checkout stayed clean.

Two independent readers challenged draft `043f4d0`, ran both implementations and checked each other's findings. The coordinator reproduced the key differences. One repair round produced `337daa41d684971daf769ba49835f13731e2cae4`. The [regression driver](../../phase95g10/review_refs.py) retains the reproductions.

| Reproduction | Draft behavior | Repair |
| --- | --- | --- |
| List `sample.rs:6:4` before `sub/other.rs:2:4`, type a dot and press Enter | The nested file won even though the original picked the first file. | Treat the explicitly empty root parent as present when [scoring paths](../../src/plugins/symbol-score.k1). |
| Type `OTHER.RS:2:4` for a lowercase result | Enter opened the lowercase file. Red showed no matches. | Apply smart case before ranking equal labels. |
| Press Alt-P or F4 | Alt-P dismissed the picker. F4 left the preview visible. | Toggle the preview after checking custom actions. Update layout and keep the selection for all three symbol commands. |
| Begin indexing after dispatch and reply with a timeout | The picker closed immediately. | Recognize the timeout locally before masking server errors, then retry when indexing finishes. |
| Begin numeric `7` and string `"7"`, then end numeric `7` | The picker continued waiting. | Use the guest's text key for references. Preserve token types for the progress overlay. |
| Send 66 progress events with fidget enabled | The 64-event inbox blocked the server reply. | Move one pending event per poll to the bounded, ordered callback queue. If both queues fill, cancel the search and report the error. |
| Grant progress and references to the same worker | A suspended picker could not receive its own progress callback. | Reject the combination at startup. Only the overlay needs a progress grant. |
| Return 4,097 rows in an 80-column terminal | The extra counter clipped the last digit of the total in the initial prototype. | Give the full truncation message priority when space is tight. |

## Verification

The [run log](../../migration/phase95/runs/16.md) records revisions and hashes. See the [commands](../../migration/README.md#phase-95g10-checks), [comparison contract](../../phase95g10/contract.md) and [worker protocol](../../phase95g10/abi.md).

| Check | Result |
| --- | --- |
| [Frozen comparison](verified.json) | All 424 scored files matched Git. All 136 comparisons passed, with 18 public and 16 reserved cases in each of four builds. No skips. |
| [Additional journeys](regressions.json) | 24 per build against both originals, including empty parents, nested files, combining marks, duplicate ranges and batches through 1,024 entries. |
| [Interleaving](stale.json) | Obsolete results arriving after a new request and an empty result during indexing. Both originals and all four candidates matched. |
| [Review cases](review.json) | Seven comparisons on all six builds plus two K1 checks for incompatible grants and bounded queue overflow. |
| [Live checks](live.json) | 60 per candidate build covering permissions, forged data, interruption, cross-file jumps, dirty buffers, cancellation, large replies, reload, progress and the demo. The installed pair repeated all 60. |
| [Worker protocol](channel.json) | Both worker profiles exercised zero to 4,097 records, a fully filtered first batch, two cancellation points and three corrupt replies. |
| [Combined commands](../../phase95g10/combined_refs.py) | Six jumps per build using one plugin and server for document symbols, workspace symbols and references. |
| [Editor health](health.json) | 19 CLI checks, 11 configuration and file guards and eight direct terminal checks per build. A clean offline copy passed the same checks. |
| [Earlier checks](earlier.json) | Rust baseline, history, key input, rendering, files, language services and previous plugin batches through G.9. |
| [Latency](motion.json) | Ordinary motion p95 0.293 ms with 320 ordered callbacks. Reference filter p95 0.135 ms while a server withheld its reply. The typing test entered and erased 120 characters with one request and one cancellation. Both workloads ran at 60 Hz and excluded 20 warmups. |

Debug, release and K1 sanitizer builds passed 60 static and 277 runtime tests each. Clang ASan instrumented 1,008 K1 functions and the native port. Each worker profile passed 48 tests and each text bridge profile passed four. The [macOS leak test](leaks.py) exercised six cross-file jumps, including single results and batches, reloaded the plugin after each jump and unloaded it before exit. The editor restored terminal settings. Both runs with permission to inspect the process reported zero leaked bytes. The sandboxed attempt exited 255 without a leak count.

The [sampling script](quiet_check.py) started the latency run after two idle CPU readings above 10%. The [measurements](cpu.json) show 66% and 65% idle beforehand and 56–72% during the run. Both workloads met the 16 ms target. These are terminal measurements on this Mac with a local fixture.

The [G.5 wrapped jump](../phase-9.5-g-5/README.md) still showed 12 guides in Rust and 22 in K1 immediately after `16G`. That inherited difference stays separate from the reference lookup comparisons. The G.7 and G.8 suites used the supported 65-row case and complete-frame capture introduced in G.8. The previously intermittent quick-save and document picker suites passed in this run.

## Limits and rollback

- **Scope.** Only existing startup buffers under the root are eligible. Names from the server must match their exact URIs. The worker receives at most 4,096 authorized records, subject to the 4 MiB host frame and display budgets and 512 KiB worker reply limit. The guest runs in a separate process. General reference API arguments, newly discovered files, location resolution and external services remain open.
- **Known differences.** Rust can display raw server errors. K1 hides them and cancels obsolete requests. Red reports a protocol error for a negative work token. K1 ignores that invalid progress event under the existing G.6 validation rules. The pilot retains a one-line preview, its own dialog geometry and a basename in the status bar. The comparison excludes styling, preview height and the warning prefix.
- **Coverage.** The [bundled inventory](inventory.json) records seven working workflows and six blockers. The [ungranted load diagnostics](diagnostics.json) are separate from the authorized terminal checks. The reference profiles passed 39 bundled tests each. Of 258 API entries, 137 have partial evidence and 121 are open. The [full milestone](../../ROADMAP.md#phase-95-acceptance) remains open.
- **Rollback.** Omit `--grant-references` to turn off this command. Restore both saved G.9 executables or rebuild from `phase-9.5-g-9`. No file conversion is required.
