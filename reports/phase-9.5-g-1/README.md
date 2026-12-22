# Phase 9.5G.1 · Bundled pickers

**Two shipped scripts now work unchanged in the K1 editor.** [Try the buffer and theme pickers](../../README.md#try-reds-bundled-pickers). Ten other default plugins stop at registration. The session restore plugin registers but fails on startup. The [Phase 9.5 gate](../../ROADMAP.md#phase-95-acceptance) remains open.

## Using the pickers

- **BufferPicker** lists recent buffers and marks modified ones. It selects the alternate file when available. Filter, switch with Enter or split with Ctrl-S or Ctrl-V. F4 and Alt-P toggle the preview of the selected line. Edits appear before saving. The required workspace permission also grants edit access to open buffers.
- **ThemeBrowser** previews Red and Red Light. Escape cancels, Enter commits the choice for this session, and a later plugin command sees the accepted theme. No settings file changes.

## What prevents the other plugins from running

Each entry and its modules came from Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Both original profiles accepted all 13 and passed all 39 shipped tests. The [Phase F pair](before.json) failed to open either picker. The [new inventory](inventory.json) includes command names, observed calls or the first service needed by Red's fixture, and actual terminal outcomes on four K1 builds. A service request in the original fixture identifies a dependency. It does not establish live behavior.

| Plugin | Original workflow | First K1 limit or result |
| --- | --- | --- |
| agent | AgentModel requests AgentListModels | Missing `agent:model_rerouted` |
| barbecue | Startup requests DocumentSymbols | Missing `editor:state_restored` |
| buffer_picker | BufferPicker opens a picker and reads editor info | Opens, filters, previews, splits and switches |
| cool_search | Entering Insert after search calls ClearSearchHighlight | Missing `search:highlighted` |
| fidget | Startup creates and updates an overlay | Missing `lsp:progress` |
| git | GitDashboard startup requests UnwatchDirectory | Missing `filesystem:changed:1502` |
| indent_guides | Startup reads the viewport and sets decorations | Missing `editor:state_restored` |
| inlay_hints | Startup requests InlayHints | Missing `viewport:changed` |
| lsp_symbols | LspDocumentSymbols requests DocumentSymbols | Missing `lsp:progress` |
| neotree | NeoTree requests ListDirectory | Missing `editor:panes_restore` |
| project_search | ProjectSearch reads config and storage and opens a picker | Missing `workspace_search:first_match` |
| session_restore | Startup reads settings and saved state | `editor:ready` fails at the first blocking configuration read |
| theme_browser | ThemeBrowser opens the native picker | Previews, cancels and accepts the two K1 palettes |

The [diagnostic test](../../phase95g/diagnostics.py) exposes the rejected subscription in a temporary worker build. [The results](diagnostics.json) identify the first rejection in registration order. More dependencies can follow it. The [Lua adapter](../../native/plugins/src/bindings.lua) permits blocking configuration reads inside a task. The ready listener in session restore runs outside that queue.

The [static scan](../../phase95g/inventory_g.py) found literal references to 210 of the 258 registered calls, helpers and events in 47 shipping files. It follows direct `red`, `ctx` and `util` calls and literal subscriptions. It excludes tests and cannot resolve every dynamic call. The private `agent:changes` notification has no schema row. The [register](../../migration/phase95/coverage.tsv) tracks actual implementation evidence separately.

## Ownership and review

1. [The Lua worker](../../native/plugins/src/dialogs.lua) retains callback data. Each action receives a copy. The [workspace](../../src/plugins/picker-locations.k1) checks grants, exact names and UTF-8 byte boundaries before displaying a line or opening a split. A script cannot use a preview path to read an unopened file.
2. [The dialog host](../../src/plugins/dialog-host.k1) keeps the modal active while Lua handles a shortcut. [Pending input](../../src/plugins/picker-input.k1) follows only the same generation, command and picker continuation. A different prompt receives none of those keys.
3. The [painter](../../src/cli/paint.k1) uses the highlighted theme until the prompt closes. The workspace owns the accepted setting. The original configuration file stays unchanged.

Two readers independently challenged `709c4dc` and cross-checked findings on debug and optimized builds. In the draft, typing `x` immediately after F4 could delete a document character. The [first repair](../../migration/phase95/FINDINGS.md#batch-g1) kept input in the picker and corrected empty-query selection, actions with no matches, validation, copied payloads and cleanup after the request limit. [Protocol revision 2](../../phase95g/review.md) records the changes. The [initial baseline](../../phase95g/baseline.json) stayed fixed at `f674475`.

## Verification

All 241 input hashes matched `365b706a52b8d74b7d47eccf21eac0a201633083`. The two original CLI profiles agreed twice. The comparison caught ten altered observations and a deliberately broken row selection in each original profile. See the [check commands](../../migration/README.md#phase-95g1-checks) and [run notes](../../migration/phase95/runs/7.md).

| Evidence | Result |
| --- | --- |
| [Picker comparisons](verified.json) | 10 public and 24 held-out journeys matched on each of four builds. Checked modal content, marked row, preview, query, active text, revision, dismissal and unchanged disk bytes. |
| [Review reproductions](regressions.json) | Eight cases per build against both original terminals. Included rapid input, empty selection, action-only handlers, malformed lists and event isolation. |
| [Native interaction](live.json) | Eight checks per build for theme colors, persisted session choice, cancellation, dirty buffers, permission denial, both splits, queued paste, reload and replacement. |
| [Worker boundary](../../phase95g/channel_g.py) | Both worker profiles passed the original scripts, duplicate labels, action correlation, bad replies, the 32-call limit and subsequent reuse. |
| [Standalone editor](health.json) | 19 CLI, 11 guard and eight direct terminal checks per build. The clean offline build passed these checks too. |
| [Earlier regressions](earlier.json) | The original Rust baseline and the editor, language, host, workspace, package, dialog, service and agent suites passed. |
| [Input response](motion.json) | Editor median 0.248 ms and p95 0.352 ms. A 1,000-row picker measured 0.047 ms median and 0.070 ms p95. Both met the 16 ms target. |

Debug, optimized and K1 sanitizer builds ran 40 static and 174 runtime tests each. The separate Clang ASan build instrumented 793 K1 functions and the native port. Each worker ran 34 tests. Each Unicode bridge profile ran two. No required comparison failed or was skipped. The 11 blocked plugins above remain known compatibility gaps.

The motion run used both engines and a package at 60 Hz. All 320 notifications arrived in order. The picker run checked 121 selection changes. Both excluded 20 warmups. The editor-only macOS leak check reported zero leaked bytes and restored the terminal after six cycles of filtering, toggling, theme preview, cancellation and reload. The installed binaries matched the scored hashes.

## Limits and rollback

The trial uses one live preview line and two built-in themes. It leaves other theme assets, settings persistence, arbitrary disk previews, full ranking, multi-pane layouts and wider callback coverage open. K1 supports two panes in Vim mode. Each redisplay consumes a host request. The command limit is 32. While an action runs the dialog can retain 256 input events and 128 KiB of paste. Overflow discards the burst.

For rollback restore the editor and worker together from `phase-9.5-f` at `c62788f` and omit the new scripts. No saved state conversion is needed. [The next proposed batch](../../migration/phase95/PLAN.md#follow-up-from-run-7) covers search highlight events. Full integration still requires separate authorization for a live provider smoke test.
