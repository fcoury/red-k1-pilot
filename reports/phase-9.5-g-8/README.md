# Phase 9.5G.8 · Incremental document outlines

**The original Red document symbol picker now supports up to 4,096 entries.** [Try the larger example](../../examples/outline/preview.py) with `env -u NO_COLOR python3 -B examples/outline/preview.py`. Wait for `Loaded lsp_symbols`, open `:LspDocumentSymbols`, type `step_1023` and press Enter. The editor should land at line 1,029, column 4. Use Page Up and Page Down to navigate or Escape to cancel.

## How it works

- **Keep the existing grant.** The [command](../../src/cli/README.md#document-symbol-permission) can show symbols for the current document and navigate to a checked selection. Neither timers nor updates add access to other files or edits.
- **Show results as they arrive.** Up to 64 entries still open together. For a larger outline, Lua opens an empty picker and schedules zero-delay timers. The [worker adapter](../../native/plugins/src/dialogs.lua) invokes the original callback and sends at most 64 new display rows per timer. The plugin retains the selection data. K1 verifies every update against its [document targets](../../src/language/symbols.k1).
- **Keep input live.** K1 [merges new matches](../../src/plugins/dialogs.k1) into the current query. If the user selects a row during an outstanding update, the editor remembers the row they saw and drains the callback. A later match cannot redirect that jump. A retired worker cannot navigate.
- **Show the real limit.** For 4,097 symbols, the first label is `Loading 0/4097 symbols`. The next reads `Loading 64/4096 symbols`. At completion, the picker says `4096 symbols (results truncated: first 4096 of 4097)`. The full total stays available even though only the retained prefix can be selected.

## Comparison and review

The previous checkpoint was `75ff182`. The [frozen journeys](../../phase95g8/baseline.json) in `8c48468` use Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, the unchanged Lua plugin, the same local stdio fixture and fresh temporary homes. Two runs of each original profile agreed. The comparator caught eleven altered observations and a plugin mutation that miscounted the final rows.

Two independent readers tested `2e5dc1a`, cross-checked each other's findings and verified the long-label case. One repair round corrected process liveness, paging, scroll retention, initial truncation count and private selection copying. The [review](../../phase95g8/review.md) describes the reproductions and the timing check. The [protocol](../../phase95g8/abi.md) ties updates to the same command, call, picker, timer and append offset.

## Results

All 381 scored inputs matched candidate `924279f80da608200e05cfa632041c6dafb03628`. See [how to reproduce](../../migration/README.md#phase-95g8-checks) and [run 14](../../migration/phase95/runs/14.md).

| Check | Result |
| --- | --- |
| [Frozen comparison](verified.json) | All 116 matched. Each of four builds passed 13 public and 16 reserved journeys with zero failures and skips. |
| [Extra comparisons](regressions.json) | 23 per build against both Rust profiles. Covered sizes around batch boundaries, trees, flat results, UTF-16 positions, paging, scroll retention, long names, filtering and cancellation. |
| [Large results](limits.json) | Observed the first status directly from the terminal stream, final status, filtered selection, preview and jump at 4,096 and 4,097 entries. Both landed at 4096:4. |
| [Controlled worker](channel.json) | 20 checks per profile. The 4,097-entry case delivered 64 updates with no repeated or missing rows. Invalid handles, calls, offsets and future selections were rejected. |
| [Live probes](live.json) | 42 per build. Tested input before and during updates, selection against new matches, restart, cancellation, resize, malformed data, worker death, replacement and the actual 1,024-function demo. |
| [Editor health](health.json) | 19 CLI, 11 file and configuration guards and eight PTY checks in each build. The clean offline build passed. |
| [Earlier results](earlier.json) | Rust baseline, history, keyboard, rendering, files, language tools and prior plugin suites through G.7. The [G.7 adapter](../../phase95g8/previous_z.py) reran 36 unchanged probes and confirmed the previous 65-row rejection is now a successful selection. |
| [Latency](motion.json) | Ordinary cursor response p95 2.744 ms over 320 movements with ordered callbacks. Filter response p95 1.287 ms over 60 edits with 29 updates during typing. Both ran at 60 Hz and excluded 20 warmups. |

The filter measurement uses the actual release editor, VM and plugin. The local test relay paces each update by 18 ms to keep the workload active. It times the typed character or restored placeholder reaching the terminal. It requires all 64 updates to reach the final count.

Debug, optimized and K1 sanitizer builds each passed 56 static and 253 runtime tests. Clang ASan instrumented 963 K1 functions and the native port. Both worker profiles passed 45 tests each and each text bridge profile passed four. The release editor restored the terminal with zero leaked bytes in macOS leaks after six selections, reloads and unload. The installed pair matched the verified release executables.

**Terminal sampling.** Two runs of the original extra suite caught partial redraws after Page Down, Page Down, Page Up. The first and last presses select the same item, so waiting only for that item could return mid-paint. The first mismatch showed indices 7–12 followed by 14. The second showed 8–12 followed by 7. The final jump still reached 8:4. The [per-key check](paging.py) required two consecutive equal frames and produced [the same pages](paging.json) across both Rust profiles and four K1 builds. The [second driver](terminal_v2.py) kept the rapid key sequences, waited for a stable screen and reran all 23 supplemental journeys. The [settled pages](rapid.json) matched across all six builds. The Git candidate, protected expectations and reserved cohort stayed unchanged.

## Limits and rollback

- **Scope.** One active document outline under the existing grant. Generic live picker updates, workspace-wide symbol queries and references remain open. The pilot uses its own dialog layout and one-line preview. Intermediate screen counts depend on polling. Separate protocol and controlled terminal tests verify the updates.
- **Limits.** Retain the first 4,096 entries including children. Nesting is limited to 64 levels. Individual display frames stay under 512 KiB. The normalized response and the estimated aggregate display data each have a 4 MiB budget with envelope space reserved. The private Lua copy can use up to 2 MiB per group of at most 64 rows. Oversized data can fail before the row limit. Human input after completion pauses the deadline. Active loading uses the existing three-second command budget.
- **Compatibility.** [Seven of 13 bundled workflows](inventory.json) run. The ungranted [diagnostic](diagnostics.json) is separate from the granted terminal check. Both Rust profiles passed all 39 original plugin tests. Of 258 host entries, 134 have partial evidence and 124 are still open. This batch extends a working plugin. The [full phase gate](../../ROADMAP.md#phase-95-acceptance) and live provider checks remain open.
- **Rollback.** Omit the plugin and grant on the next launch, or restore both G.7 executables from the saved pair. Rebuild from `phase-9.5-g-7` if necessary. G.7 rejects lists over 64 entries. No documents or saved sessions need conversion.
