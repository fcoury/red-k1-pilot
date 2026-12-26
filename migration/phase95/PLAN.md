# Plan

[Phase 9.5](../../ROADMAP.md) runs between the Phase 9 host pilot and Phase 10. The target is behavioral compatibility with the pinned Red 0.23.0 host and its shipped plugins, including live agent integration. Keep the existing guest process boundary for now. Phase 10.5 owns runtime replacement.

**December 26, 2026.** [Batch A](../../reports/phase-9.5-a/README.md) covered active documents. [Batch B](../../reports/phase-9.5-b/README.md) added workspace queries, history, view state and ordered events. [Batch C](../../reports/phase-9.5-c/README.md) added local packages, modules, configuration, owner storage and reload. [Batch D](../../reports/phase-9.5-d/README.md) added modal interaction. [Batch E](../../reports/phase-9.5-e/README.md) added timers, exact tool grants, streamed output and read-only file queries. [Batch F](../../reports/phase-9.5-f/README.md) added controlled local agent conversations and reviewed file tools. [Batch G.1](../../reports/phase-9.5-g-1/README.md) started compatibility with the unchanged buffer and theme pickers. [Batch G.2](../../reports/phase-9.5-g-2/README.md) added document search and the unchanged cool_search plugin. [Batch G.3](../../reports/phase-9.5-g-3/README.md) runs the session plugin's ready handler and restores a saved single-pane workspace. [Batch G.4](../../reports/phase-9.5-g-4/README.md) added the opt-in exit hook and a real save-and-reopen cycle. [Batch G.5](../../reports/phase-9.5-g-5/README.md) added scoped viewport delivery and indentation guides. [Batch G.6](../../reports/phase-9.5-g-6/README.md) runs the original fidget progress overlay with a local language server. [Batch G.7](../../reports/phase-9.5-g-7/README.md) enables the original document symbol picker for up to 64 rows. [Batch G.8](../../reports/phase-9.5-g-8/README.md) extends the picker to 4,096 entries with incremental updates. [Batch G.9](../../reports/phase-9.5-g-9/README.md) adds live workspace symbol queries for authorized startup files. [Batch G.10](../../reports/phase-9.5-g-10/README.md) finds references across those files and retries when indexing finishes. [Batch G.11](../../reports/phase-9.5-g-11/README.md) draws type and parameter hints at the ends of visible lines. [Batch G.12](../../reports/phase-9.5-g-12/README.md) displays a single-window file breadcrumb bar. [Batch G.13](../../reports/phase-9.5-g-13/README.md) adds enclosing symbols to that bar with a separate read-only grant. [Batch G.14](../../reports/phase-9.5-g-14/README.md) enables opt-in clicks on those symbols. [Batch G.15](../../reports/phase-9.5-g-15/README.md) displays file trails in both split panes. [Batch G.16](../../reports/phase-9.5-g-16/README.md) adds independent read-only symbol trails in two panes. [Batch G.17](../../reports/phase-9.5-g-17/README.md) enables opt-in navigation from either symbol trail. [Batch G.18](../../reports/phase-9.5-g-18/README.md) adds read-only Find in Files with cancellable regex queries. [Batch G.19](../../reports/phase-9.5-g-19/README.md) opens a checked search result in the current pane. [Batch G.20](../../reports/phase-9.5-g-20/README.md) opens a match below or on the right. [Batch G.21](../../reports/phase-9.5-g-21/README.md) recalls Find in Files queries and restores a draft. [Batch G.22](../../reports/phase-9.5-g-22/README.md) switches between regex and literal matching. [Batch G.23](../../reports/phase-9.5-g-23/README.md) shows and hides the selected-line preview. [Batch G.24](../../reports/phase-9.5-g-24/README.md) exports completed searches to a read-only results panel. [Batch G.25](../../reports/phase-9.5-g-25/README.md) opens authorized panel rows in the current pane. [Batch G.26](../../reports/phase-9.5-g-26/README.md) adds mouse selection and double-click opening for those rows. [Batch G.27](../../reports/phase-9.5-g-27/README.md) scrolls the results with the wheel. [Batch G.28](../../reports/phase-9.5-g-28/README.md) adds opt-in hidden files and filter reset. [Batch G.29](../../reports/phase-9.5-g-29/README.md) adds independent access to ignored files. [Batch G.30](../../reports/phase-9.5-g-30/README.md) switches both visibility filters with Ctrl-E. [Batch G.31](../../reports/phase-9.5-g-31/README.md) restores one seeded Project Search row without taking focus. [Batch G.32](../../reports/phase-9.5-g-32/README.md) saves a checked export alongside the session and reopens the document independently of panel permission. [Batch G.33](../../reports/phase-9.5-g-33/README.md) opens a read-only workspace for the unchanged AgentHistory command. [Batch G.34](../../reports/phase-9.5-g-34/README.md) is a fixture-only GitDashboard trial. Ordinary Git repositories remain unsupported. The compatibility unit remains open.

| Batch | Ledger units | Required work |
| --- | --- | --- |
| A | snapshot, transactions, owned-undo | Run Red's unchanged Lua edit template. Verify scalar ranges, atomic edits, revision checks, owner-specific undo, permissions and no implicit saves. |
| B | state-events | Complete documents, history, buffers, selection, window state, display coordinates, event payloads and ordering, including nonactive buffers and async handlers. |
| C | packages | Discovery, manifests, modules, host versions, activation, configuration, persistence, helpers, task lifecycle and reload rollback. |
| D | ui | Panels, pickers, dialogs, composers, overlays, decorations, gutter signs, bars, workspaces, theme resources, focus and cleanup. |
| E | services | Timers, file operations, search, watches, processes, companion requests, Git, language services and permission policies. |
| F | agent-tools | Provider adapters, permission prompts, tool routing, read and write calls, revision checks, cancellation and conversation lifecycle. Compare controlled sessions before any authorized live smoke test. |
| G | compatibility | Run the shipped plugins unchanged. Verify all host entries, helper semantics, error paths, resource limits and simultaneous services. Record remaining gaps and require a final phase decision. |

Split these groups further as needed. [The coverage register](coverage.tsv) lists each contract item and its initial batch. Run `env -u NO_COLOR python3 -B migration/phase95/inventory.py` to verify it. Enabling an item for only one engine or command type keeps it partial. Use a new held-out cohort for each changed candidate. The [ledger](PROGRESS.json) records the active units and the [run notes](runs/1.md) record exact scope and budget.

### After [run 40](runs/40.md)

**Next for review.** Exercise the directory listing and tree panel contracts through the unchanged `:NeoTree` command. Use the existing root and grant policy for ordinary supported directories. Use disposable directories for tests. Verify populated, empty, denied and changed listings, selection, close and reopen. Account for Git availability and watch requests explicitly. Keep navigation, writes and persistence disabled. Prove the workflow in the terminal before counting it.

**Then group contract checks.** Start with the 25 Lua-only `util.*` entries and the [existing probes](../../phase95c/regressions_c.py). Compare each helper by name at load time and command time, including null, Unicode, failures and object identity through mutation. Identical [Lua source](../../native/plugins/src/values.lua) alone does not prove equivalent behavior. For shared operations cover each applicable engine. Reuse prior builds and passing evidence only when the contract permits and relevant hashes match. Record the dependency hashes and run the new probes. Require `env -u NO_COLOR python3 -B migration/phase95/inventory.py --require-full` to pass before declaring Phase 9.5 complete.

### Follow-up from [run 35](runs/35.md)

Proposed G.30 covers [Ctrl-E](../../reference/plugins/project_search.lua#L254) in Find in Files. First record the four starting combinations in Rust. The guest uses the inverse of the hidden flag for both next values. Require both matching grants, one confirmation and one save. Check partial permissions, mixed settings, stale results, reset, cancellation, restart and histories. Keep link following separate.

### Follow-up from [run 34](runs/34.md)

Proposed G.29 covers [Alt-I](../../reference/plugins/project_search.lua#L248) in Find in Files. First observe Rust with root and nested exclusions, conflicting rules, mixed hidden and ignored paths, reset and saved filters. Require a separate opt-in for ignored files. Keep links, metadata, private state and configuration excluded. Recheck stale panels and destinations before opening. Leave link following and session restoration outside this batch.

### Follow-up from [run 33](runs/33.md)

Proposed G.28 covers the [Alt-H hidden-file filter and F6 reset](../../reference/plugins/project_search.lua#L245) in Find in Files. Start with disposable dotfiles and directories. Compare Rust's badges, rescans, reset behavior and preferences. Require explicit authorization for the same search command before exposing hidden content, including after a restart. Keep ignored files, private state and configuration files, paths outside the root and symbolic links excluded. Check that stale results cannot open after a filter change. Leave Alt-I, Alt-F, Ctrl-E and panel persistence for separate decisions.

### Follow-up from [run 32](runs/32.md)

Proposed G.27 covers wheel scrolling in Project Search Results. First observe the [editor’s routing](../../reference/src/editor.rs#L15110) and [panel scroll rules](../../reference/src/plugin/panel.rs#L4846). Check scroll distance, focus, selection, margins, clipping and limits on short and long lists. Test keyboard and mouse activation after scrolling. A wheel event alone must never open a file. Preserve read-only panels, breadcrumb clicks and editor ownership outside the panel. Leave broader mouse editing, arbitrary panels and session persistence for separate decisions.

### Follow-up from [run 31](runs/31.md)

Proposed G.26 covers mouse selection and double-click activation in Project Search Results. First record Red's [mouse routing](../../reference/src/editor.rs#L15066) and [row identity checks](../../reference/src/plugin/panel.rs#L5825). Compare clicks after scrolling, resize, changes of focus and re-export. A single press may select but must never navigate. Require the existing G.25 authorization and validation on double-click. Preserve breadcrumb hit testing and read-only panels. Leave wheel behavior, general plugin panels, persistence and wider file visibility for separate decisions.

### Follow-up from [run 30](runs/30.md)

Proposed G.25 covers [activating an exported match in the current pane](../../reference/plugins/project_search.lua#L431). First record what Rust does on Enter, especially after the query, selection or saved file changes. Check the target, cursor, focus, panel lifetime and both histories. Bind each row to the exported search, require the matching panel and open grants, and reuse [G.19 validation](../../src/plugins/project-open.k1). Reject stale or substituted targets before any navigation. Keep split activation, session persistence, restoration and new file visibility separate.

### Follow-up from [run 29](runs/29.md)

Proposed G.24 covers [exporting Find in Files results to a panel](../../reference/plugins/project_search.lua#L367). First record how Rust handles Ctrl-Q, including empty and pending searches, and how it transfers focus. Compare the title, row order, text, resizing, dismissal and return to the editor. Keep Ctrl-Q’s quit guard outside the authorized picker. Start with a read-only snapshot of completed results. Leave opening panel rows, persistence, session restoration and changes to file visibility for later decisions.

### Follow-up from [run 28](runs/28.md)

Proposed G.23 covers [showing and hiding Find in Files previews](../../reference/plugins/project_search.lua#L266) with Alt-P and F4. First verify how Rust dispatches those keys relative to its [built-in preview shortcut](../../reference/src/ui/picker.rs#L3844). Compare selection, list height, paging and scrolling with the preview visible and hidden. Check the first match, late results, resized terminals, mode changes and navigation after toggling. Preserve search permissions, file visibility and history. Defer panel export, restoration and changes to file visibility.

### Follow-up from [run 27](runs/27.md)

Proposed G.22 covers the [Alt-R regex toggle](../../reference/plugins/project_search.lua#L242). Compare the same query as a regex and as literal text in the original picker. Record the badge, match columns, invalid patterns, immediate refresh, persistence and restoration. Exercise quick toggles during a pending search, history recall, failed storage writes and selection in the current pane or a split. Keep existing visibility rules in force. Leave hidden files, ignored paths, symlink following, export and panel restoration for separate decisions.

### Follow-up from [run 26](runs/26.md)

Proposed G.21 adds [search history navigation](../../reference/plugins/project_search.lua#L319) with Ctrl-H and Ctrl-L. First record Rust’s behavior for empty history, repeated queries, a saved draft, both list ends and switching project roots. Check how the terminal distinguishes Ctrl-H from Backspace. Reuse the existing per-root history, debounce and cancellation paths. Recalling a query must never open a result or save a new entry by itself. Leave filter controls, panel export and restoration for later batches.

### Follow-up from [run 25](runs/25.md)

Proposed G.20 covers [opening a result in a split](../../reference/plugins/project_search.lua#L235) with Ctrl-S or Ctrl-V. Start by recording Rust’s target direction, active pane, sibling cursor and history writes for a new file, a reused file and a second view of the same file. Test the two-pane limit, tiny screens, cancellation, changes on disk and private file aliases. Reuse the G.19 location and identity checks. Keep search-only and current-pane grants unchanged. Leave panel export, filter persistence and panel restoration for later work.

### Follow-up from [run 24](runs/24.md)

Proposed G.19 adds Enter on a [project search result](../../reference/plugins/project_search.lua#L288). Start with navigation in the current pane and a separate explicit permission. Compare Rust’s selection, dismiss and history callbacks on temporary files. Bind a choice to the exact visible query, result ID and saved bytes. Check changed files, aliases, replaced directories, moved private state, dirty buffers, Unicode byte columns and cancelled or superseded results. A search-only command must remain unable to open a file. Defer opening in a split, exporting to a panel and restoring panel state.

### Follow-up from [run 23](runs/23.md)

Proposed G.18 starts with [Find in Files](../../reference/plugins/project_search.lua#L29). The [inventory](../../reports/phase-9.5-g-17/inventory.json) stops at `workspace_search:first_match`. Use a temporary project and the original plugin to record opening the picker, replacing a query during the 100 ms delay, receiving the first match and final list, clearing the query and dismissing the picker. Track cancellation and ignore late results by request ID. Keep search read-only and confined to the approved root. Treat history, filter persistence, selection, export and panel restoration as separate work unless needed to run the initial flow. Record any additional registration blockers before counting the workflow as usable.

### Follow-up from [run 22](runs/22.md)

Proposed G.17 covers clicking an enclosing symbol in a split. Start by checking whether Rust changes focus before delivering a click to the inactive pane. Test shared and distinct documents, clipping in both directions, visible hit regions and stale actions after resize, edit, focus, buffer switch, reload and close. Require a separate navigation grant. Allow only the clicked pane’s verified symbol selection start. Preserve the G.16 read-only behavior and keep arbitrary file opening out of scope.

### Follow-up from [run 21](runs/21.md)

Proposed G.16 covers read-only symbol trails in split panes. Start by recording Red’s requests for two views of one buffer and for two different buffers. Compare separate cursor locations against a shared outline and check delayed replies, focus changes, edits, reload and both close orders. Require explicit authorization for every document sent to a local language server. Keep today’s file-only mode usable without a provider. Multi-pane navigation and external providers remain separate.

### Follow-up from [run 20](runs/20.md)

Proposed G.15 covers file trails in split panes. Compare Red’s [window bars](../../reference/src/plugin/window_bar.rs) with a temporary two-file workspace. Start with display only. Check independent labels and clipping, active window changes, switching buffers, resize, both close orders, header row accounting, inlay ranges and cleanup. Preserve the earlier single-pane behavior for existing grants. Multi-pane symbol requests and cross-pane navigation remain separate.

### Follow-up from [run 19](runs/19.md)

Proposed G.14 covers symbol clicks in one pane. Compare Red’s [bar action](../../reference/plugins/barbecue.lua#L741) with a temporary document and a local symbol provider. Start with a separate navigation grant. Resolve a click against the visible segment, check its owner, window, file and revision, and allow only the corresponding symbol’s UTF-16 selection start in the active document. Test clipped labels, wide glyphs, separators, edits, reload and stale or forged destinations. Preserve both read-only grants. Multiple simultaneous bars, opening other paths and live services remain separate.

### Follow-up from [run 18](runs/18.md)

The [inventory](../../reports/phase-9.5-g-12/inventory.json) now has nine working bundled workflows and four blockers. For G.13, extend [barbecue](../../reference/plugins/barbecue.lua) to show the enclosing symbol chain for the active file. Start with a read-only, explicitly granted local symbol provider and one window. Compare nested symbols at UTF-16 range boundaries, fallback while an outline refreshes and invalidation after edits or file switches. Keep the G.12 file-only grant usable without access to symbols. Window bar actions, multiple simultaneous bars and live providers remain separate.

### Follow-up from [run 17](runs/17.md)

For G.12, start with Red’s [barbecue plugin](../../reference/plugins/barbecue.lua), which shows a breadcrumb bar above each editor pane. Begin with the file and directory segments in a single window and the fallback when no symbol provider is available. Check path truncation, theme changes, cursor movement, reload, teardown and the row reserved for the bar. Test with the existing hints enabled to catch visible-range changes. Leave symbol ancestry, actions and multiple windows for later batches unless their behavior is required for this first path.

### Follow-up from [run 16](runs/16.md)

G.10 completes the third command of the symbol plugin. The [inventory](../../reports/phase-9.5-g-10/inventory.json) still has six blocked workflows. For G.11, start with [inlay hints](../../reference/plugins/inlay_hints.lua). Compare activation, the visible range, the 120 ms refresh timer, UTF-16 positions and labels against a temporary stdio server. Reject replies for old views. Check that the plugin clears its decorations and cancels work on disable or unload. Keep general decorations and live providers separate.

### Follow-up from [run 15](runs/15.md)

The [inventory](../../reports/phase-9.5-g-9/inventory.json) still records seven working bundled workflows and six blockers. For G.10, start with the original `LspReferences` command in the same plugin. Compare positions at and around a reference, the wait for active progress to finish, handling the current location, and navigation across authorized files. Check cancellation and stale responses before supporting more paths. Use the same isolated stdio setup. External language servers, providers and unresolved locations remain separate.

### Follow-up from [run 14](runs/14.md)

The [inventory](../../reports/phase-9.5-g-8/inventory.json) still records seven working bundled workflows and six blockers. G.8 deepens document symbol coverage. For G.9, start with the original `LspWorkspaceSymbols` picker. Use a local language server to compare the empty query, delayed queries while typing, busy status, replacement and out-of-order results. Keep search authority separate from document symbols. Limit navigation to explicitly authorized workspace targets and test cancellation and path changes. Leave references and actual external providers separate.

### Follow-up from [run 13](runs/13.md)

Seven bundled workflows now run and six still have [blockers](../../reports/phase-9.5-g-7/inventory.json). For G.8, extend the document symbol picker to larger outlines. Start with the original plugin's transition from 64 to 65 items. It opens an empty picker and uses zero-delay timers to populate it. Compare loading status, batched updates, filtering during loading, cancellation, selection and replacement. Keep callbacks tied to the correct picker and revision, verify the limits on serialized data and measure keyboard response while work is pending. Keep workspace-wide symbols and references separate.

### Follow-up from [run 12](runs/12.md)

Six bundled workflows run. Seven still have [blockers](../../reports/phase-9.5-g-6/inventory.json). For G.7, start with the original `lsp_symbols.lua` document symbol picker. The plugin now reaches its icon configuration callback. Expose only the required settings and compare how the original handles missing or disabled icons. Use an isolated language server to request document symbols, open the picker and navigate to a selection. Test scope, coordinate conversion, cancellation and stale replies. Workspace-wide symbol search and references need their own checks.

### Follow-up from [run 11](runs/11.md)

Five of the 13 bundled plugins have working workflows in the [inventory](../../reports/phase-9.5-g-5/inventory.json). The viewport grant is limited to one focused pane. Keep the [wrapped jump and callback differences](FINDINGS.md#batch-g5) visible until broader view and event parity work.

For G.6, start with the original `fidget.lua` progress overlay. Reproduce its registration and activation against Red. Use a local language server fixture to compare progress begin, report and end, simultaneous tokens, resize, timeout, cancellation and cleanup on replacement or worker loss. Verify editor metadata, timer ownership and visible overlay updates. Keep real services disabled. The progress subscription also blocks `lsp_symbols`, which needs separate workflow tests.

### Follow-up from [run 10](runs/10.md)

The [inventory](../../reports/phase-9.5-g-4/inventory.json) records four working bundled workflows. Nine other plugins still stop at an unsupported subscription. The single-pane session plugin now saves and reopens clean buffers. Keep split and panel persistence, arbitrary paths and native recovery open.

For G.5, tackle the events and viewport data used by the shipped `indent_guides` plugin. Start by comparing the active viewport before and after restore, scrolling, resize and buffer changes. Include the [counted wrapped-motion discrepancy](FINDINGS.md#batch-g4) and distinguish it from saving the current view. Verify the timing of `editor:state_restored`, `viewport:changed` and `theme:changed` with the original. Give any listener that needs visible document text a narrowly scoped permission. Do not silently add document access to ordinary listeners.

Only enable notifications that have real delivery and cleanup. The plugin also needs activation snapshots, theme and indentation fields, color helpers and decoration lifetimes. Keep that remaining work explicit if the next batch covers only its prerequisites. The full phase still requires the [roadmap checks](../../ROADMAP.md#phase-95-acceptance) and separate authorization for live provider testing.

### Follow-up from [run 9](runs/9.md)

The [current inventory](../../reports/phase-9.5-g-3/inventory.json) covers the two pickers, search and the startup side of session restoration. Nine bundled plugins still need additional event subscriptions and the related operations.

For G.4, complete the clean-session round trip. Compare the original `before_exit` snapshot and filter, then support narrowly authorized writes to the owner’s private `latest` entry. Define the capture permission separately from permission to restore. Check workspace scoping, conflicts with external updates, unsaved buffers, interrupted shutdown and deadline handling. Prove that a clean quit followed by startup restores only eligible files. Never replay a write against real preferences.

The [G.2 follow-up](#follow-up-from-run-8) covers startup priorities. Splits, panels, native recovery, broader paths, the remaining plugins and the final API and live provider checks stay open.

### Follow-up from [run 8](runs/8.md)

Three unchanged default plugins now run their scoped workflows. [The latest inventory](../../reports/phase-9.5-g-2/inventory.json) shows nine failures at registration and one at editor readiness.

For G.3, address the first failure in the unchanged `session_restore` plugin. Start with startup metadata, configuration and owner-local storage reads in ready callbacks. Reproduce the original test that explicit startup files take precedence. Use disposable projects. Verify clean, missing and stale state and that an unreadable or untrusted path cannot silently open a file. Keep document mutation and configuration authority separate. Record the remaining restore and before-exit work before attempting broader restoration.

The [G.1 follow-up](#follow-up-from-run-7) lists the other outstanding event, presentation and service dependencies. Preserve search event ordering and the term permission while extending callbacks. The final phase decision and separately authorized live smoke test remain open.

### Follow-up from [run 7](runs/7.md)

Use the [bundled plugin inventory](../../reports/phase-9.5-g-1/inventory.json) to choose the next bounded piece. Ten default plugins stop at an unsupported subscription. Session restore registers and fails when the editor becomes ready. Keep those failures visible until real event delivery and the required host operations work.

For G.2, start with the unchanged `cool_search` plugin. It exercises two search events, a command to clear highlights and the distinction between ordinary and search motions. Compare highlight appearance and removal in both terminals. Verify cancellation and cleanup across buffer changes and reload. Keep event payloads and edit authority separate.

Then address activation and event-time reads, viewport and layout events, decoration and overlay lifetime, language-service progress, project search, panels and session recovery. Agent work must also cover the private `agent:changes` notification. Keep [the full acceptance criteria](../../ROADMAP.md#phase-95-acceptance) in force. No live test has been authorized.

### Follow-up from [run 6](runs/6.md)

Start G by mapping the pinned bundled plugins to the remaining rows in [the register](coverage.tsv). Run unchanged plugins in disposable homes and capture the first unsupported operation in each workflow. Prioritize shared dependencies, including persistent UI and focus, service lifetime, and provider bindings. Keep the compatibility unit open until the full gates have evidence.

The local provider trial does not cover production provider adapters, session persistence, automatic context, model selection, queued follow-ups, all agent tools or the complete pane. A live smoke test still needs separate authorization and disposable data. Never infer a full pass or an authorization to publish from a local trial.

### Follow-up from [run 5](runs/5.md)

The agent trial exercised a controlled local provider and disposable documents. Preserve prompt ownership, permission decisions, cancellation and revision checks. Never carry ordinary plugin grants into a read-only agent invocation.

The service trial leaves file mutation, watches, indexed path search, regex and first-match notifications, guest cancellation by search ID, companion RPC, Git status and language-service bindings open. The fixed executable grant does not cover custom process input, raw streams, environment overrides or arbitrary working directories. The [register](coverage.tsv) keeps these limits visible. Exercise these APIs, the remaining UI cases and unmodified plugins before considering full-phase verification.

### Follow-up from [run 4](runs/4.md)

The [interactive trial](../../phase95d/contract.md) covers pickers, input fields, confirmations and composers. It exercises one active modal resource per command. The ledger records the trial, while the [register](coverage.tsv) tracks the full D scope.

- The local service trial tested cancellation and result ordering with a slow provider. Extend to live picker updates only after tying the provider, handle and generation lifetimes together.
- Before full compatibility verification, run additional UI trials for persistent panels and focus restoration, then for overlays, decorations, gutter signs, bars, workspaces and theme resources. Compare creation, update, focus, dismissal, error and cleanup on unload or failed replacement. Preserve the ordinary editor's keyboard and render suites.
- Reconcile remaining picker ranking, composer editing, callback variants, bindings and controls against the original UI and unchanged plugins. A modal pass alone cannot close the D rows.

### Follow-up from [run 3](runs/3.md)

Keep the local [package scope](../../phase95c/contract.md) explicit. The worker supports Lua and a standalone Husk entry. The C rows in the register still require full configuration, more package types, dependency handling, resource discovery, logging, general asynchronous tasks, test execution, full shutdown behavior and shipped-plugin checks. Reconcile the [revised worker messages](PARITY.md#batch-c-protocol-revision-2) when extending UI lifetime management. Preserve the paired editor and worker when rolling back.

### Follow-up from [run 2](runs/2.md)

The ledger counts bounded batches. A passing batch does not mean every API in that group is complete. Keep the remaining B items in the register. Address scratch creation and closing, read-only splits, open-by-name and location, viewport and focus events, editor restoration, history reversion and search notifications alongside their dependencies. Before the Phase 9.5 gate, reconcile partial fields, timing, jump-list behavior, all guest bindings and the unmodified plugin suite.

Recover progress with `env -u NO_COLOR python3 -B ~/.codex/skills/migration/scripts/progress.py --dir migration/phase95 status`. Reconcile source, receipts and pinned tool versions before proceeding. Resume only the active batch. Keep the last compatible worker and editor together for rollback. Do not move the Phase 9 branch.
