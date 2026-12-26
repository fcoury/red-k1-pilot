# Parity

Phase 9.5 starts with Red host 0.23.0. See [the first batch contract](../../phase95/contract.md), [original style and test rules](../../MIGRATION.md) and [the phase gate](../../ROADMAP.md#phase-95-acceptance). Each batch needs an independent Rust witness, explicit failure probes, held-out comparison, real terminal coverage, earlier regressions and a review of resource lifetime and input responsiveness.

## Batch G.36 Lua value helpers

Use [keyed package probes](../../phase95g36/probes.py) at load time and inside a command. Compare typed output, command visibility and the phase of failure. Check source mutations and identity before serialization. Scope verification to the pinned Lua-only keys. Preserve the [prior build dependency](../../reports/phase-9.5-g-35/earlier.json) and use [version 2](../../phase95g36/contract.md) for scoring.

## Batch G.35 directory panels

Use the [terminal contract](../../phase95g35/contract.md). Verify directory order, names, kinds, active selection, movement, close and focus. Preserve the host's root and file exclusions. The newer observer distinguishes actual labels from icons and dividers. Ordinary listings use the same Unicode order as tree panels.

## Batch G.34 read-only Git status

Use the [Git status contract](../../phase95g34/contract.md). The original Red fixture receives actual status bytes under a controlled process ID. Compare its heading, sections, labels and selection with the live K1 terminal. Check navigation, close, reopening, unchanged files and process denial separately. The fixture accepts dialog keys only, so keyboard checks on the workspace use K1 directly.

## Batch G.33 read-only workspace

Use the [history contract](../../phase95g33/contract.md). Compare real edits, row identities, diff lines, filter behavior and focus after close. Hold opening and closing input inside the modal. Verify the disabled revert action at the keyboard and worker boundary. The ordinary history API keeps its previous response schema.

## Batch G.32 export, exit and restart

Use the [two-launch contract](../../phase95g32/contract.md). Compare the actual reopened row and document. In the [query-change control](../../phase95g32/controls.py), require the original export until another export replaces it. Preserve ordinary session restoration after a grant downgrade. Inspect stored bytes and decoded values for duplicate text, and worker requests for unauthorized delivery.

## Batch G.31 seeded read-only restore

Match [one visible row](../../phase95g31/contract.md), the active file, editor focus and cursor after movement in both plugin load orders. Rust displays stale saved text. The pilot must reject it before worker delivery. [The controls](../../phase95g31/controls.py) exercise this difference and check pending changes, grants, close and denied activation.

## Batch G.30 combined visibility

Use the [contract](../../phase95g30/contract.md), [action checks](../../phase95g30/abi.md) and [results](../../reports/phase-9.5-g-30/README.md). Match both next flags to the inverse of the previous hidden value. Check the combined action as one continuation and one confirmed preference change. The [G.29 replay](../../phase95g30/previous_combined.py) retains all other cases and checks denial without both grants. The original G.29 script stays unchanged.

## Batch G.29 ignored project search

Use the [version 2 agreement](../../phase95g29/contract.md) with the unchanged guest, the new reserved cohort and [separate grant](../../phase95g29/abi.md). Check ordered results in one file and verify private data exclusion separately. The [review cases](../../phase95g29/review_ignored.py) preserve the first recall fixture, all four reopen combinations and the whole-badge thresholds. G.28 hidden access alone still respects ignore rules. [Results](../../reports/phase-9.5-g-29/README.md).

## Batch G.28 hidden project search and reset

The G.28 protocol tightens the configuration boundary. In G.19 the editor could publish a row pointing at the loaded configuration and then reject Enter. The [versioned G.19 replay](../../reports/phase-9.5-g-28/prior_open.py) requires zero matches, no row or line disclosure, no navigation and unchanged history. The existing late switch to a configuration alias still has to fail on Enter. The original G.19 suite remains intact.

Use the [comparison contract](../../phase95g28/contract.md) and [permission protocol](../../phase95g28/abi.md). Compare the complete picker state with one matching file. For multiple files Rust publishes parallel batches, so check the set and the first visible selection separately. Keep empty and pending changes, masking, restart, stale opens, rejected replies and both directions of an ignore negation in coverage. Require explicit visibility permission on top of search. See [results](../../reports/phase-9.5-g-28/README.md).

## Batch G.27 scrolling with the wheel

Compare [the wheel journeys](../../phase95g27/contract.md) by visible row text, ANSI selection, file, cursor, dirty state, split, both histories and disk bytes. Use the next key to check focus. Confirm that the worker receives no navigation request until a separate authorized Enter or double-click. Exercise zero, large distances, resize, stale reports and partial input. Preserve the existing mode when K1 and Rust start in different modes.

## Batch G.26 selecting and opening with the mouse

Compare [SGR button reports](../../phase95g26/contract.md) in real terminals. Check the selected row using ANSI backgrounds, the active file, cursor, split, dirty flag, histories and saved bytes. Keep fast click pairs in one input burst and verify the exact 400 ms cutoff independently with a supplied monotonic timestamp. Check the transition between visible, hidden and closed panels, including the case where a breadcrumb grant independently owns terminal mouse tracking.

## Batch G.25 opening an exported result

Compare the [selected row](../../phase95g25/contract.md), panel title, visible locations, active file, cursor, mode, unsaved flag and pane before and after Enter. Verify that a second selection opens from the same panel and q closes it. Compare both histories, filters and disk bytes. Count terminal cells for placement and UTF-8 bytes for search locations. Check cancellation and stale results separately because K1 stages navigation asynchronously and rejects changed files.

## Batch G.24 exporting a completed search

Compare the [original and candidate](../../phase95g24/contract.md) at the picker, focused panel and return to editing. Check row text, position and ANSI selection colors, scroll and page movement, resize, dirty state, histories, preferences and disk bytes. Repeat in light and dark windows. Use separate [failure probes](../../phase95g24/live_panel.py) for incomplete searches, faulty replies, deferred keys, close and owner loss. Keep the earlier K1 cancellation window for asynchronous file opening. Rust completes selection synchronously.

## Batch G.23 showing and hiding project previews

Compare the query, badge, visible row positions, marked match, selected preview text, page movements, final cursor, pane, preferences and disk. The [observer](../../phase95g23/reference_preview.py) compares the selected line across Rust’s surrounding context and the K1 single-line preview. Both profiles must detect a guest that ignores the toggle.

The [live checks](../../phase95g23/live_preview.py) hold query, timer, first, final and preview replies. They also exercise malformed acknowledgments, cancellation, navigation, stale files and reset on reopening. See [the contract](../../phase95g23/contract.md), [protocol](../../phase95g23/abi.md) and [commands](../README.md#phase-95g23-checks).

## Batch G.22 toggling regex and literal searches

The [reference driver](../../phase95g22/reference_literal.py) captures the displayed query, mode badge, results and columns, saved settings and both histories. Compare actual Alt-R actions through the unchanged plugin in preview, Enter and split cases. Use a single searchable result file. Test forbidden flags, malformed responses, cancellation, delayed callbacks, storage conflicts and independent owners separately.

See the [contract](../../phase95g22/contract.md), [protocol](../../phase95g22/abi.md), [live checks](../../phase95g22/live_literal.py) and [reproduction commands](../README.md#phase-95g22-checks).

## Batch G.21 recalling queries

The [terminal observer](../../phase95g21/reference_recall.py) reads the query field independently of the selected row. Compare matching lines, cursor and final pane alongside both lists before and after dismissal. The Rust picker keys on the title. K1 partitions the same order by owner and root. Record this privacy difference explicitly.

[Live checks](../../phase95g21/live_recall.py) cover both input encodings, normal Backspace, draft recovery, asynchronous replacement and grant isolation. The [channel checks](../../phase95g21/channel_recall.py) reject stale or forged callbacks without adding any history messages. See [the contract](../../phase95g21/contract.md) and [commands](../README.md#phase-95g21-checks).

## Batch G.20 opening a result in a split

Compare Ctrl-S and Ctrl-V through the unchanged plugin. The [reference driver](../../phase95g20/reference_split.py) observes the picker, both panes and the active cursor, switches focus twice, then checks saved history. The [contract](../../phase95g20/contract.md) separates two-pane comparisons from the original's ability to open a third pane.

The [worker checks](../../phase95g20/channel_split.py) mutate the callback's rows and action bindings. The [live checks](../../phase95g20/live_split.py) delay or forge replies, change paths, resize the terminal and exercise the older grants. See the [protocol](../../phase95g20/abi.md) and [commands](../README.md#phase-95g20-checks).

## Batch G.19 opening a selected project result

Drive Enter through the [original Lua selection handler](../../reference/plugins/project_search.lua#L288) in a temporary workspace. Compare the marked row, active file and text, Vim position, dirty state, mode, errors and query history. Keep identical saved bytes on disk. The [contract](../../phase95g19/contract.md) lists allowable presentation differences. Compare stored history within the same project, independent of the enclosing file format.

The [host probes](../../phase95g19/live_open.py) hold the final reply, substitute result fields and change the path or its contents. The [worker probes](../../phase95g19/channel_open.py) exercise a genuine selection and require immediate rejection of invalid choices. Keep stricter stale-target protection and the inherited non-boundary panic separate from parity totals. See [the protocol](../../phase95g19/abi.md) and [commands](../README.md#phase-95g19-checks).

## Batch G.18 Find in Files

Drive the unchanged [project search plugin](../../reference/plugins/project_search.lua) on the original Rust releases and K1 with local fixtures. Compare the title, typed query, status, selected match, filename, annotation, detail, final editor state and bytes on disk. Normalize only the differences in the [comparison agreement](../../phase95g18/contract.md). Check multi-file membership independently of the parallel traversal order. Require the marked first result before comparing a sorted copy.

The [protocol tests](../../phase95g18/channel_find.py) check the exact responses from the guest. The [live checks](../../phase95g18/live_find.py) hold individual request stages, alter replies and verify that an obsolete match never replaces the new result. The [review cases](../../phase95g18/review_find.py) cover ignored files, renamed state, line regex behavior and truncated labels. See the [commands](../README.md#phase-95g18-checks).

## Batch G.17 split-pane symbol clicks

Send the same terminal press to Rust and K1 with the [original plugin](../../reference/plugins/barbecue.lua) and temporary projects. Compare both bars and their styling, hit coordinates, pane and document identity, cursor positions before and after switching back, mode, file contents and request counts. Resolve a symbol only from the clicked window’s visible chain. A non-action header cell can still change focus.

The [review checks](../../phase95g17/review_press.py) also compare Insert, Escape, shared undo and individual undo after changing files. The [live probes](../../phase95g17/live_press.py) challenge forged targets and delayed replies. Test terminal tracking and restoration [directly](../../phase95g17/terminal_press.py). Record the stricter K1 rules separately from matched results. See the [protocol](../../phase95g17/abi.md), [contract](../../phase95g17/contract.md) and [commands](../README.md#phase-95g17-checks).

## Batch G.16 split-pane symbol trails

Use the original [barbecue.lua](../../reference/plugins/barbecue.lua) with the [isolated stdio fixture](../../phase95g16/server.py). Compare both trails, colors, current-symbol emphasis, visible rows, focus, cursor, mode, dirty state and disk bytes. Compare the two startup submissions and distinct requested files after splitting. Allow duplicate requests for a revision to coalesce. Verify no lookup on cursor motion once resolved.

The [crossed reply cases](../../phase95g16/regressions_scopes.py) deliver the two outlines in both orders. The [live probes](../../phase95g16/live_scopes.py) inspect the actual document traffic for denied files. The [review suite](../../phase95g16/review_scopes.py) also replays delayed initialization, incremental updates and saves containing text. Keep stronger path isolation separate from matching Rust behavior. See the [protocol](../../phase95g16/abi.md), [contract](../../phase95g16/contract.md) and [commands](../README.md#phase-95g16-checks).

## Batch G.15 split-pane file trails

Run the [original plugin](../../reference/plugins/barbecue.lua) with shared and distinct documents. In each frame compare both trail texts, foreground and background colors, divider placement, visible document lines, focus, mode, cursor, dirty state and errors. Check files after exit. Use the [contract](../../phase95g15/contract.md), [worker protocol](../../phase95g15/abi.md) and [commands](../README.md#phase-95g15-checks).

The [live checks](../../phase95g15/live_panes.py) delay and corrupt real replies, test session cleanup and validate active inlay ranges in both layouts. The [review checks](../../phase95g15/review_panes.py) separate the inherited Save As difference from the exact cursor and scroll comparisons.

## Batch G.14 symbol clicks

Drive [SGR mouse reports](../../phase95g14/reference_jump.py) through a real terminal. Compare the same one-based cell, bar text and styling, document rows, cursor, mode, dirty flag, error flag and disk bytes. The initial Rust observations included two widths below K1’s minimum. [Version two](../../phase95g14/revision_jump.py) keeps the original 21 other cases and uses 49 columns for the two clipping checks. The initial reserved set was never scored.

Use the [review probes](../../phase95g14/review_jump.py) for mode transitions, repeated presses and incomplete reports. Visual and Visual Line explicitly record the inherited difference before a press. The three resize-prompt cases exercise only K1. [Live checks](../../phase95g14/live_jump.py) challenge identity, lifetimes and worker output. [Raw PTY checks](../../phase95g14/terminal_jump.py) inspect mouse modes and terminal restoration. See [commands](../README.md#phase-95g14-checks).

## Batch G.13 symbol breadcrumbs

Run the same [barbecue script](../../reference/plugins/barbecue.lua) with a [local server](../../phase95g13/server.py). Hold activation replies and compare request method, URI, count, file trail, nested labels, emphasis, colors, document rows, cursor, dirty state and disk bytes. Check both ends of half-open UTF-16 ranges, overlapping scopes, duplicate labels, fallback and refresh. See the [contract](../../phase95g13/contract.md) and [commands](../README.md#phase-95g13-checks).

The [review cases](../../phase95g13/review_chain.py) cover deferred saves, table names and icon colors during theme selection. The [live checks](../../phase95g13/live_chain.py) challenge grants, provider failures, stale messages, cycles, worker loss, coexistence with hints and the separate picker. Measure cursor response and asynchronous bar updates separately.

## Batch G.12 file breadcrumbs

Run the [unchanged Lua plugin](../../reference/plugins/barbecue.lua) in real terminals without a symbol provider. Compare styled segment text, contents beneath the bar, scroll position, mode, cursor, dirty state and saved bytes. Check blank and closed bars separately. Verify that the active file’s content height changes from 22 to 21 rows at 80 by 24 cells and returns to 22 on unload.

The [review suite](../../phase95g12/review_bar.py) checks both pane-closing orders, buffer switching near EOF, Unicode widths, themes, settings and an explicit Save As difference. The [live checks](../../phase95g12/live_bar.py) also cover invalid and expired frames, timing, registration, path scope, reload and both load orders with inlay hints. See [commands](../README.md#phase-95g12-checks).

## Batch G.11 inlay hints

The [inlay comparison](../../phase95g11/reference_hints.py) runs Red’s unmodified plugin and a local stdio server. Compare the requested visible range, end-of-line text, RGB foreground, italic emphasis, cursor, mode, dirty state and original disk bytes. Test lifecycle, debounce, retry, reply order and authority over the visible layer separately.

Keep the [first baseline](../../phase95g11/baseline.json) intact. One input specified half a surrogate pair. The [revised baseline](../../phase95g11/baseline-v2.json) uses three valid offsets around that character, repeats the 17 unaffected cases and freezes fresh reserved inputs. [Review tests](../../phase95g11/review_hints.py) require both Rust’s rendering of the invalid offset and K1’s rejection followed by recovery. No reserved case from the first baseline was scored.

## Batch G.10 find references

Use [the original command](../../reference/plugins/lsp_symbols.lua#L211) through a real terminal and a [scripted peer](../../phase95g10/server.py). Compare the request, current-line exclusion, visible labels, picker count, preview, file, cursor, mode, warnings and saved bytes. Check the full warning text after removing the terminal-specific marker. See the [contract](../../phase95g10/contract.md) and [reproduction commands](../README.md#phase-95g10-checks).

Check delayed and obsolete responses, crossed cancellation, automatic jumps and forged selections. Run the [review cases](../../phase95g10/review_refs.py) against both Rust profiles and all four editor builds. Compare progress with a separate fidget owner. Exercise bounded overflow and same-owner rejection in K1. Measure filter latency while the server withholds results.

## Batch G.9 workspace symbols

Run Red's unchanged `LspWorkspaceSymbols` command in real terminals with [a controlled server](../../phase95g9/server.py) and two startup documents. Compare the empty query, follow-up text, busy state, displayed rows, kind filtering, annotations, icons, count, preview, active file, cursor, dirty state and saved bytes. Keep the server gate closed until the loading or searching state is visible. Preserve the query even if the server returns a broader set. Ignore padding, colors, spinner phase and surrounding preview height.

The [controls](../../phase95g9/controls_w.py) check actual animation, repeat search on empty Backspace and response delay. [Additional cases](../../phase95g9/regressions_w.py) include nested files and crossed replies. Keep the existing basename in the K1 status bar and verify the nested file by its preview path and document text. The [live checks](../../phase95g9/live_w.py) also cover errors, replacement, cancellation, file authorization and malformed replies.

## Batch G.8 incremental outlines

Drive the [same original plugin](../../reference/plugins/lsp_symbols.lua) over the 64/65 boundary with the [G.7 local server](../../phase95g7/server.py). Compare final status, visible ordering, tree and icon glyphs, preview text, selected index, jump, dirty state and saved bytes. The [limit checks](../../phase95g8/regressions_z.py) also read the first terminal paint before screen polling can miss it. Keep the full received count separate from the number of retained rows.

Verify intermediate calls separately using the actual VM and [correlated responses](../../phase95g8/channel_z.py). Hold a real update at a known offset in the [live probes](../../phase95g8/live_z.py) before sending a query, Enter or Escape. For the [prior suite](../../phase95g8/previous_z.py), account for all G.7 checks, including the 65-row case whose expected outcome changed from rejection to a jump.

## Batch G.7 document symbol picker

Drive [the unchanged plugin](../../reference/plugins/lsp_symbols.lua) in both native terminals using the [same local server](../../phase95g7/server.py). Require the opened URI and negotiated hierarchical symbol support. Compare the rendered rows in order, guide and icon glyphs, annotation, coordinate, count, selected index, preview content, cursor and unchanged bytes. Ignore padding, color, dialog geometry and extra surrounding lines. The [comparison](../../phase95g7/reference_y.py) captures visible state before each action. It checks the final file and cursor after dismissal.

The [extra journeys](../../phase95g7/regressions_y.py) compare actual error text, the trailing empty row, disconnection after validation, icon settings and rank ties. Separate [native probes](../../phase95g7/live_y.py) challenge stale and forged responses, cancellation and the 64-entry boundary. Keep the fuller incremental picker as a distinct comparison.

## Batch G.6 progress overlay

Run [the original plugin](../../reference/plugins/fidget.lua) in the Rust and K1 terminals. The [local server](../../phase95g6/server.py) waits for the opened document and requests creation of a progress token. Require the advertised capability and matching null reply before sending progress. Compare row order, text, padding, spinner versus completion, RGB foreground and bold style, terminal position, mode, errors and disk bytes. Normalize the active spinner's phase only. Require actual frame changes and elapsed removal time separately.

The [additional comparisons](../../phase95g6/regressions_p.py) cover deadline behavior, same-token reuse, order within a single drain versus separate deliveries, decimal strings and oversized composed titles. The [host probes](../../phase95g6/live_p.py) exercise queue pressure, explicit grants, worker retirement and malformed or forged effects. No live language provider participates.

## Batch G.5 indentation guides

Run the same [unchanged Lua plugin](../../reference/plugins/indent_guides.lua) against the pinned Red terminal and the K1 host. The [comparison](../../phase95g5/reference_v.py) captures real 80 × 24 terminal rows with ANSI styling, including guide coordinates, foreground, emphasis, active file, mode, dirty state and cursor. Check the saved bytes independently. Public and reserved receipts cover the frozen journeys. Extra reviewer cases are reported separately.

For [event checks](../../phase95g5/events_v.py), retain the raw traces. Count a repeated identical cursor and viewport pair at nested command boundaries as one transition. Require new dimensions in K1 even if Red returns the pre-resize cache. Keep the accepted K1 theme session-only. Validate the open modal's guide colors with [live probes](../../phase95g5/live_v.py).

## Batch G.4 session saving

[The two-launch comparison](../../phase95g4/reference_x.py) uses the same Lua script in each real terminal. The isolated Red trial uses `trial:latest` in a fresh preferences file. The K1 grant uses the actual plugin name and a directory-scoped `latest` key in a private owner file. Both must actually quit and reopen. Compare version, working directory, saved indices, paths, dirty flags, window target, wrap and viewport, cursor positions, visible rows, file order and document bytes. Check Unix time against the duration of the run. Exclude only the temporary path prefix, exact timestamp and derived screen column `vx`.

The K1 implementation limits capture to an explicit startup owner, a matching root, one pane, at most 16 buffers and eligible files under the G.3 rules. Red can record a missing path. K1 omits it, as restoration cannot load it. A read-only launch never writes automatically. A user who immediately quits a canceled reopen keeps the previous snapshot. [Review probes](../../phase95g4/review.md) separately verify the inherited viewport behavior and K1's stronger integer protection.

This supersedes the G.3 limitation on the shutdown payload only for granted captures. Other hooks retain their previous exit behavior. Panel intent, full session recovery and delivery of state-restored events remain open.

## Batch G.3 startup sessions

The [comparison](../../phase95g3/contract.md) starts real terminals with a byte-identical copy of the bundled Lua. It seeds the same logical session in temporary Red preferences and the K1 private owner store. The Red trial uses the local plugin ID `trial` to keep the installed bundled defaults disabled. K1 uses `session_restore`. The [channel suite](../../phase95g3/channel_r.py) tests the original ready handler with deferred config and storage replies, including the native-resume branch. K1 itself never advertises a core resume.

Each ready turn permits a read of the current owner's storage. Settings are supplied at load and the optional working directory is visible only to the granted ready callback. K1 limits restoration to an explicit startup source, a matching working directory and workspace root, and a pristine buffer before input. Its [file restrictions](../../phase95g3/abi.md) are narrower than unrestricted Rust restoration. The initial file boundary gained protected descriptor identities during [review](../../phase95g3/review.md). Logs use the pilot's bounded warning channel and omit extra diagnostic objects.

The editor emits no panel intents or state-restored notification in this batch. The shutdown callback still has no session snapshot. Neither a restore nor this trial's exit sequence automatically updates the saved state.

## Batch G.2 search

[The contract](../../phase95g2/contract.md) covers Vim mode in the native terminal. [The observer](../../phase95g2/reference_s.py) captures real colored cell runs in both editors. It compares current and other match backgrounds, visible document text, active file, dirty flag, cursor, mode, query and error class. A cursor block hides the underlying match on one cell. The additional [review controls](../../phase95g2/review.md) cover rapid input and trailing terminal erase cells.

Red includes the term in its highlight and clear events. K1 omits it unless the owner has the matching search grant. This prevents an ungranted listener from seeing a word taken from a document. The unchanged plugin needs only the event, mode and cause. [The event comparisons](../../phase95g2/events_s.py) opt in for the observer. [The terminal checks](../../phase95g2/live_s.py) pair that observer with an ungranted owner.

The [text bridge](../../native/search.rs) exports nonempty UTF-8 byte ranges through a caller-owned buffer. The [K1 side](../../src/editor/search.k1) checks count and error sentinels before using any ranges. This dependency is temporary. See the [removal plan](../../ROADMAP.md).

## Batch G.1 bundled pickers

The [frozen agreement](../../phase95g/contract.md) compares two unchanged plugin scripts. The [original protocol](../../phase95g/abi.md) and [review revision](../../phase95g/review.md) describe the paired worker and editor. Cancellations retain their null value. An action carries an optional original index. A redisplay names the earlier action call. K1 validates the generation, command, call and file binding before using queued events. A new handle cannot inherit them.

The [source map and workflow results](../../reports/phase-9.5-g-1/inventory.json) distinguish SDK references from executed calls. The pinned host schema omits a private [agent change notification](https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/editor/agent_changes.rs#L129). Keep that dependency visible separately. Palette aliases remain metadata. A session-only choice between two themes, one live preview line and splits of open Vim buffers cover part of Red's behavior. The [remaining gate](../../ROADMAP.md#phase-95-acceptance) still applies.

## Batch F agent tools

The [agreement](../../phase95f/contract.md) and [local transport](../../phase95f/abi.md) separate three checks. The [Rust observer](../../phase95f/oracle.rs) drives the original tool parser and editor dispatcher. The [channel test](../../phase95f/channel_f.py) replays the same agent notifications in the Red CLI and both workers. The [terminal suite](../../phase95f/live_f.py) exercises K1 decisions and an external, controlled process. This transport is specific to the trial. Live provider protocol compatibility remains open.

The observer uses a marked temporary root and only doc.md. Compare all read page fields, write flags, relative destination, content, clean/dirty state and disk bytes. Group failures by cause, excluding machine-specific paths and prose. Every successful write receipt must match the independently observed live revision. The public and reserved cases use zero or one write. [Additional sequences](../../phase95f/regressions_f.py) record each disk image and revision before the next step. After an error the editor's final snapshot and last successful revision must still agree.

The local editor requires separate read and write grants and a fresh human decision on each call. A page of unsaved text can be shared after approval. This batch refuses dirty writes. A changed save consumes the read. An unchanged save preserves the revision and allows a later request for a separate decision. Refusal suppresses further file prompts for that turn. The editor checks that the provider itself is still alive even if another process retains its socket.

## Batch E services

The [comparison agreement](../../phase95e/contract.md) and [initial interface](../../phase95e/abi.md) are frozen. The Rust authoring worker simulates time and processes. For file queries the fixture receives explicit replies modeled on Red's directory and workspace-search payloads. These comparisons test script behavior and callback identity. The K1 checks run native scans and tools in isolated roots. [Independent terminal checks](../../phase95e/live_e.py) verify the resulting file locations, displayed text, cancellation, protected paths and process cleanup.

The review extended the native return codes. A listing can report -3 for a regular leaf or -4 for a missing entry. Return the original path, empty entries and a specific error in a successful result table. Links, invalid paths and state files remain denied. Job polling returns -5 on raw output beyond the combined 2 MiB limit. Count every byte before line decoding. Report the limit and a single exit with null code. A line exceeding 256 KiB produces one error and the next valid line may still arrive within the total budget. Invalid UTF-8 produces an error. The original runtime uses lossy decoding.

Only Lua commands with an exact file grant can read saved files. Only a tool grant naming the owner and alias with an exact argument vector permits launch. Event listeners may use the clock, schedule and cancel timers, and stop an owned process. They receive no document, process launch or file-query permissions. The host schedules at most one queued timeout while allowing cancellation until dispatch. Release stale generations without invoking their callbacks.

The worker accepts nonnegative fractional milliseconds by truncating to integer milliseconds and accepts unsigned decimal strings. A successful request returns exactly one Lua value and a failed request returns nil plus the error. A process stream's stop helper returns zero values. Direct kill and timer cancellation return one nil.

The [second cohort](../../phase95e/reserved-v2.json) binds the same [frozen public baseline](../../phase95e/baseline.json) to new reserved inputs after isolating the inherited picker runner. [Renewal](../../phase95e/recheck_e.py) requires two passes of each Rust profile and refuses to overwrite existing commitments. The original editor and worker artifacts remain unchanged. See [the picker finding](FINDINGS.md#batch-e).

## Batch D dialogs

The [original agreement](../../phase95d/contract.md) and [initial wire format](../../phase95d/abi.md) remain frozen. The review added optional `annotation` and `search_path` strings on picker rows. A picker may supply `selection_set:true` for an explicit empty ID. A missing initial selection and an explicit empty ID have different meanings. The original 1-based row index crosses back to the worker after filtering. There is no file lookup for a search path.

The worker stages callback forms of `open_picker`, `open_input`, `open_confirm` and `open_composer`. A suspended helper and a callback compete for one pending dialog. Drain runnable work first. A second opening replaces the first silently. The worker sends a request when the active command has no other runnable work. Only the latest continuation can receive the answer. Picker item, query, status, selection and close operations apply to a staged picker before display. Post-display updates require future live handle support.

K1 checks the active command and child stream before and during the wait, then again on submission. A malformed frame, unsolicited byte or closed connection retires that worker. Normal dismissal returns the selected index, submitted text, true or JSON null. The adapter translates cancellation to zero return values for `ui.input`, two nils for `ui.pick`, false for `ui.confirm` and an empty table for cancellation callbacks. No dialog grants access to a document.

The original CLI supplies keyboard steps and renderer text. The terminal comparison waits for the complete visible set of title and expected labels, closes the dialog, reads command results and requests an independent document snapshot. It samples the status line after that request to distinguish an interim frame from completed navigation. Layout and palette are tested separately. The [terminal probes](../../phase95d/live_d.py) check highlighted items, declined actions, saved bytes, history, timeouts, focus and resize.

## Batch C protocol revision 2

Keep the [original comparison](../../phase95c/baseline.json) and [initial interface](../../phase95c/abi.md) fixed. The following changes supersede the staging and teardown sequence after review. They affect the editor and matching worker together. The original CLI outcomes, comparison fields and file checks remain unchanged.

1. When the previous generation advertises `exports:true`, send `prepare:true` on the candidate load. Resolve modules and validate registration first. Only a two-field reply with the matching ID and `prepared:true` permits export. The original load deadline covers every step.
2. Reserve the old worker for export. Send the candidate its next ID, `op:"activate"` and the exported `state`. An explicit JSON null reaches `state_import`. A never-activated owner returns `inactive:true` in place of state. Forward that flag to skip import. Explicit reload always activates.
3. Validate the final catalog, messages and conflicts before publishing. Keep earlier commands on failure. No worker may issue new module requests after preparation. A script that mutates its own Lua variables during a successful export can observe that change if a later step fails.
4. A Lua worker can advertise `before_exit:true` in its catalog. After draining saves, send `op:"exit"` only to idle workers requesting that hook. Close other streams as in Phase 9. The worker runs deactivation on clean teardown. Forced termination may preempt cleanup.

Only three settings from the six scalar transport fields overlap the Red public settings. Lua sees `theme`, `relative_line_numbers` and `scrolloff`. GetConfig uses the frozen snapshot and the same callback queue as live requests. An independent callback starts its own task. A suspended task retains its own cancellation key. See [the regression inputs](../../phase95c/regressions_c.py).
