# Phase 9.5G.21 · Recall Find in Files queries

**Ctrl-H recalls an older query. Ctrl-L moves forward and restores your draft.** Try the [temporary project](../../README.md#recall-a-project-search). It seeds `width` and `stroke`. Type `sky` and use the two keys to browse both searches and return to `sky`. Editing a recalled query starts a fresh draft.

## Permission and ownership

The [Rust picker](../../reference/src/ui/picker.rs#L3835) handles both keys before consulting the [plugin’s shortcut list](../../reference/plugins/project_search.lua#L90). Its [navigation state](../../reference/src/ui/picker.rs#L1187) survives the return to the draft. Every recall goes through an ordinary query change. K1 follows that path without changing the worker or adding another permission.

| Operation | Picker history | Plugin history |
| --- | --- | --- |
| Successful Enter | Append raw query unless blank or identical to the newest entry | Move the trimmed query to the front, discarding earlier copies |
| Successful Ctrl-S or Ctrl-V | No change | Same as Enter |
| Recall, edit, cancel, rejected or stale selection | No change | No change |
| Storage key | Host-only `picker_history_by_cwd` | `history_by_cwd` |
| Limit per plugin and resolved root | Last 100 entries, oldest first | First 100 entries, newest first |

1. **Choose the input context.** [Terminal input](../../src/cli/input.k1) distinguishes Ctrl-H (byte 8), Ctrl-L (12), Backspace (127) and the two supported CSI-u key sequences. History requires the project open grant. A search-only picker keeps its previous input behavior.
2. **Keep a private draft.** The [dialog](../../src/plugins/dialog-host.k1) copies the current root’s bounded history into its own arena. The [editor](../../src/plugins/dialog-input.k1) saves the original draft on first traversal. Query replacement discards the last selection, preview and scanner. The [project picker](../../src/plugins/project-picker.k1) uses the existing 100 ms delay and sequence checks.
3. **Commit once.** [Project history](../../src/plugins/project-history.k1) validates and prepares both lists. The [storage owner](../../src/plugins/storage.k1) commits the complete image before publishing the staged destination. Commands cannot use storage calls to read or overwrite the host’s picker list. A recalled query follows the existing plugin query path.
4. **Preserve project isolation.** Rust binds the [keyboard list to the picker title](../../reference/src/editor.rs#L16902). K1 deliberately isolates it by owner and resolved root. A G.20 plugin list lacks information about the original open mode, raw spaces and repeated queries. The keyboard list therefore starts empty on upgrade.

## Review and repairs

The starting checkpoint was `2a508d8`. Debug and release Red at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on 24 public and 16 reserved journeys. The [baseline](../../phase95g21/baseline.json) at `0bf29e5` detected 18 altered observations and a guest that substituted another query.

Two independent readers challenged `468f8ff` and checked one another’s findings. One repair round addressed these cases before reserved scoring.

| Finding | Observation | Resolution |
| --- | --- | --- |
| Extra Ctrl-L after draft recovery | Recall a query, return to a two-result draft, press Down, Ctrl-L and Enter. The draft build opened the second result. Rust refreshed the list and opened the first. | Keep navigation active after restoring the draft. Ordinary edits detach it. Before any browsing, Ctrl-L leaves the selection alone. |
| Tabs and zero-width clusters | A stored `foo\tbar` matched correctly. K1 showed a replacement glyph and lost the final letter in the result detail. Rust showed `foobar`. | The authorized project picker skips zero-cell clusters when computing and drawing the visible query and detail. Match styling still counts the underlying scalars. Both histories retain the original bytes. |
| Exact-width input | At 80×24 a 62-cell query lost its first grapheme, including a two-cell first character. | Accept the full width and clamp the caret inside the field. |
| Whitespace and malformed history | A blank match bypassed K1 validation of the current plugin list. Rust permits invalid legacy data in this case. | Under the G.21 storage rule K1 validates both lists first. Valid blank matches can open without any history write. |

An atypical variation selector following ASCII could obscure the next glyph in tmux. My captured Rust and K1 output agreed. The direct K1 grid test retained the following glyph in the prompt and result. Terminal-specific glyph widths remain a limitation. The inherited multi-file traversal order remains outside these single-target comparisons.

## Verification

Candidate `918f9789b99418c71827fdadb67344e86acec7cf` was frozen before scoring. See [run 27](../../migration/phase95/runs/27.md), the [contract](../../phase95g21/contract.md), [history rules](../../phase95g21/abi.md) and [reproduction steps](../../migration/README.md#phase-95g21-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | All 635 input hashes matched Git. Each native build passed 24 public and 16 reserved journeys. All 160 passed with zero failures and skips. |
| [Additional comparisons](regressions.json) | 32 per Rust profile and K1 build. Includes Unicode, history limits, repeated entries, row selection and splits. |
| [Review checks](review.json) | 11 controls per Rust profile and 42 checks per K1 build, including state isolation, corrupted data, private keys and restarting with different roots. |
| [Live checks](live.json) | 76 per K1 build and again on the installed pair. Includes stale and malformed callbacks, input bursts, history bounds, cancellation, permission and failure handling. |
| [Worker](channel.json) | Both profiles replaced queries, cancelled and opened valid selections. Each rejected eight invalid exchanges. |
| [Terminal](terminal.json) | Six per build, including draft restoration, Enter, refined queries, both split directions and signals during idle and busy searches. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards and eight direct terminal checks per build. A clean offline build also passed. |
| [Earlier suites](earlier.json) | Original baseline, history, keyboard, rendering, files, language services and prior plugin batches through G.20. |
| [Timing](motion.json) | Cursor p95 2.929 ms. Query echo p95 0.241 ms. Ctrl-H p95 0.192 ms. Ctrl-L p95 0.296 ms. The initial search settled in 114.1 ms including the 100 ms delay. |

The 16 ms threshold applies to ordinary cursor movement. The run delivered 320 ordered callbacks and measured 120 query edits at 60 Hz, excluding 20 warmups from each. Shortcut timings measure the visible query update. Each direction had 25 samples with the first five excluded. The [CPU samples](cpu.json) showed 18% and 24% idle before timing and 1–40% idle during measurement.

Debug, release and sanitized builds passed 83 static and 397 runtime K1 tests each. Clang ASan instrumented 1,217 K1 functions and the native port. Both worker profiles passed 68 tests and both text bridge profiles passed five. The [macOS leak check](leaks.py) restored terminal settings and reported zero leaked bytes after six recall, draft recovery, split and reload cycles.

## Earlier suite retries

The earlier terminal suites sometimes sampled before the expected screen appeared. I kept the original fixtures, timeouts and comparisons. Independent checks ran with fewer concurrent sessions where noted.

| Earlier suite | Observation and follow-up |
| --- | --- |
| G.5 | On the first wrapped jump, Rust debug showed 1:1 while release showed 51:1. All 19 comparisons per build passed when I ran one independent terminal at a time. The 24 viewport and nine event checks passed in every mode. The separate wrapped-center case retains the known 12-versus-22 guide count difference. |
| G.7 | The original Rust symbol picker lacked a selection or count in one sample. Another run with one terminal at a time captured a partial row without the position. The unmodified full rerun passed all 55 cases per build, plus error and connection checks. |
| G.14 | The ASan click check timed out after resizing twice. Three isolated repeats passed. The full rerun passed 93 live cases per build, then the review and additional comparisons passed. |
| G.15 | The original Rust profiles differed by one line of scroll in a ten-row terminal. Six focused repeats agreed. Both Rust profiles and all four K1 builds then passed the 46 review cases and 37 additional comparisons. |
| G.20 | The Rust run twice reported no marked text-file result during repeated opens. A focused run also reproduced it. Diagnostic frames showed Rust could find its own temporary preferences alongside the fixture. Four diagnostic repeats agreed. The original review passed with one terminal at a time, followed by all 32 additional comparisons. A [separate control](repeated_search.py) excluded the generated preferences and proved the same selection, undo and history across both Rust profiles and all four K1 builds. |

## Limits and rollback

- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) run within their tested scope. Agent, Git and neotree remain blocked. The original profiles each passed 39 shipped tests. [Ungranted diagnostics](diagnostics.json) remain separate. The register has 145 partial and 113 open items. The inherited G.5 wrapped-center guide count difference remains.
- **Terminal and project limits.** Backspace configured to send byte 8 is indistinguishable from Ctrl-H. Query text is limited to 4,096 UTF-8 bytes. [Earlier scan limits](../phase-9.5-g-18/README.md#limits-and-rollback) and the two-pane limit still apply. Filter controls, export and panel restoration remain future work.
- **Privacy.** Use trusted plugins. Query history stays in memory unless you configure `--plugin-state`. The shared 512 KiB state budget includes both lists. A failed write blocks navigation and leaves previous state intact. The worker is a separate process without an OS sandbox.
- **Rollback.** Omit the open and split grants for preview-only search. To return to G.20, restore the saved pair or rebuild both binaries from `phase-9.5-g-20`. The older build ignores the new key. Keep a backup of private state if you plan to switch versions.
