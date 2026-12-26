# Porting

**Batch G.36.** Verify Lua helpers in every declared phase. Count returns to distinguish a missing result from one nil. Retain the original nested references through the last call. For an expected exception discard the call's result before emitting a success marker so the encoder cannot disguise a wrong return as a helper error.

**Batch G.35.** Use one existing file grant and a matching panel registration. Keep the sorted root listing under the host's ownership. Validate the guest's final ordered entries against private immutable values. Mark the visible active file locally and expose no window path to the script.

**Future batches.** Use disposable roots in the harness. Keep production authorization portable through the existing root and grant policy. Group checks by shared contract and applicable engines. Avoid adding per-plugin command branches when an existing capability covers the operation.

**Batch G.34.** Keep status parsing and labels in the shipped Lua guest. Reserve process execution for the host. A row-only workspace uses the same input lifetime as a detail view, skips headings and makes a trailing notice visible at the last selectable row.

**Batch G.33.** Bind the history reader to one startup command. Keep selection and rendering independent of the guest. A modal owns queued keys from submission until the close acknowledgement. Pass back only supported actions. Keep recorded replacements with their original line numbers so later edits cannot change their locations.

**Batch G.32.** Freeze the location at successful export. The picker may already hold a different query by shutdown. Keep optional host metadata beside the ordinary session so permission changes and older readers can still restore the file. Save both in the existing commit. Reconstruct text only after checking the stamp and the current file.

**Batch G.31.** A panel intent names a resource. Keep its text separate and owned by the host. Recheck the current grants, owners, root, state and file before the guest receives the row and before display. A restored row has no navigation target. Reuse the frozen session, panel and inventory runners for further work.

**Batch G.30.** A shortcut that sets two flags must retain input order when it follows or precedes independent toggles. Test each mixed starting state, including a delayed reply. Normalize every reserved shortcut as Rust does before projecting guest actions. Reject competing aliases for the granted actions only. An unrelated id must not disable an otherwise valid picker.

In terminal fixtures, keep generated history and preferences outside the searchable set. With normal ignore handling, exclude the fixture's private `red/` directory as in the [G.20 split control](../../reports/phase-9.5-g-29/isolated_split.py). With Alt-I active use a pattern that cannot match its own stored form, or explicitly check for the reference's extra private hit.

**Batch G.29.** An ignored file may also be hidden. Treat both grants independently, preserve masked settings and carry each flag through selection and panel export. Bind both to the native stamp. Filtering out matches after scanning can expose private text to the guest, so exclude private files before reading. In compact pickers, reserve the full status first, fit only whole badges and keep filter hints clear of panel actions.

**Batch G.28.** Keep stored preferences separate from effective permissions. Merge only the fields a confirmed action changes. F6 changes both flags, even when another action follows before the reply. Filter changes invalidate selected rows and hidden results exported to a panel. Apply the same rule precedence at [scan and reopen](../../src/platform/walk.c). Test a negation through an unrelated caller before expanding a shared ignore reader.

**Batch G.27.** Share [the scroll calculation](../../src/plugins/project-panel.k1) between wheel events and keyboard paging. [Rust](../../reference/src/plugin/panel.rs#L3091) first bounds the viewport offset. Only a changed offset can move the selection into the permitted margin. A zero wheel step can still correct an old offset after growth. Saturate before adding and keep the lower selection bound within the list even if a resized viewport leaves fewer matches than the margin.

[Wheel input](../../src/plugins/project-panel-press.k1) and clicks share a rectangle and ownership checks. Only clicks can take focus. A wheel event leaves any completed first press attached to its original result. An unfinished mouse report expires across viewport changes. Preserve the stricter click guards when the editor owns an edit or operator.

**Batch G.26.** [Rust](../../reference/src/plugin/panel.rs#L5825) remembers a panel ID, row ID and monotonic timestamp. The snapshot is immutable in K1. Keep the row index and time inside the exporting [panel](../../src/plugins/project-panel-press.k1) so replacement or removal automatically ends the pair. Resolve each press against the painted panel and scroll position. Do not reuse screen coordinates as row identity.

The [terminal decoder](../../src/cli/input.k1) consumes incomplete mouse reports across polls. A report belongs to the view where it started. Invalidate it across resize, scroll, focus or owner changes. Drain malformed input so its suffix cannot execute as keys, without blocking callbacks or terminal shutdown. Double-click uses the same activation path as Enter.

**Batch G.25.** The [shipped listener](../../reference/plugins/project_search.lua#L431) looks up the exported ID among current search items. Preserve that lookup and compare any proposal with a separate copy of the export. The [worker](../../native/plugins/src/project_panel.lua) keeps private IDs and locations. The [host](../../src/plugins/project-panel-open.k1) owns the saved scanner key, stamp, full byte offset and location until the panel closes or is replaced. Never decode a clipped label.

A panel activation owns a single pending operation, independent of the suspended picker. Require the exporting generation, process, request, panel, marked row, source document and pane to remain current. Reuse [file staging and publication](../../src/plugins/project-open.k1) without setting either history. Drain cancellation before committing. A queued close follows the activation. A bad reply retires the owner. A stale file keeps the panel usable.

Use byte progress to drive deterministic test inputs. Four timer-limited polls can produce between four and 49 results depending on machine load. Never infer a finished scan from a fixed number of polls.

**Batch G.24.** The [original callback](../../reference/plugins/project_search.lua#L367) turns the current item list into a right-side panel. The [worker](../../native/plugins/src/project_panel.lua) checks its create, update and focus sequence. It returns identifiers and layout only. The [host](../../src/plugins/project-panel.k1) copies the ordered absolute paths, one-based lines and UTF-8 byte columns with matching text into a bounded arena. A new export, close, owner retirement or shutdown releases it. Search and frame storage can expire independently.

Each export has its own turn within the suspended picker. Preserve subsequent input until the acknowledgment arrives. Check any queued cancellation before a navigation commits. Use the exporting handle and turn when dispatching the [close listener](../../reference/plugins/project_search.lua#L431), even if another picker has opened. Retain the terminal size for the status rows and dialogs. Use one inset for document layout, splits and breadcrumb hit testing.

**Batch G.23.** [Rust](../../reference/src/ui/picker.rs#L3839) dispatches the registered action before its built-in preview shortcut. Verify the binding in the worker and use the existing suspended picker call. The [pending preview](../../src/plugins/project-preview.k1) has its own counter. Freeze search visibility when requesting the scan and use that value for every payload in it. The guest can rebuild the presentation without restarting the scan.

The prompt owns visibility and pending values. A late reply cannot republish discarded rows. Validate each expected Lua array index directly. A length check followed by `ipairs` can accept a sparse list without visiting any expected row. Require exactly the expected keys for preview updates. Keep legacy metadata outside the one-based sequence invisible to selection.

**Batch G.22.** The [project picker](../../src/plugins/project-picker.k1) tracks requested, sent and acknowledged modes separately. The existing suspended picker call carries the toggle. Its [worker](../../native/plugins/src/project_search.lua) invokes the Lua action and validates the proposed filter write, badge and search. Only K1 can persist the independently checked mode or give a scanner work. Consume request IDs even when newer input has displaced a pending result.

Keep [private writes](../../src/platform/host.c) bound to the loaded file identity as well as its bytes. Transfer the new identity on successful commit only. On a local persistence error, cancel the suspended picker before allowing the next command. Keep rejecting protocol failures and lost workers.

**Batch G.21.** The [Rust picker](../../reference/src/ui/picker.rs#L3835) handles Ctrl-H and Ctrl-L before consulting guest actions. Route them through the [K1 dialog](../../src/plugins/dialog-input.k1) with the existing open permission. Keep the composer’s input rules intact. A restored project draft is still part of a traversal until the next edit. Reuse the normal query replacement path to retire stale rows, scanners and callbacks.

[Picker storage](../../src/plugins/project-history.k1) retains exact chronological queries for Enter. The separate plugin list retains trimmed queries for Enter and splits. Keep one transaction for both, scoped to the startup owner and physical project root. The prompt arena owns copies of the recalled strings and draft. The display may skip clusters with no cells. Preserve bytes and advance scalar offsets for matching.

**Batch G.20.** Bind both shortcut descriptors to the same command and require its existing search and open grants. Keep the chosen row and direction together in [K1](../../src/plugins/project-open.k1). The [worker](../../native/plugins/src/project_search.lua) copies the final items before calling the script. That snapshot belongs to the suspended dialog until replacement, dismissal or selection. The final proposal must match the host's original direction and target.

Stage the destination only after checking the two-pane limit. Keep the staged editor alive through the history update. On success the [workspace](../../src/cli/workspace.k1) takes ownership. Preserve the inactive source's scroll offsets across the split. Fit the target with the usual cursor owner, including the second bounds check for short panes.

**Batch G.19.** [K1](../../src/plugins/project-open.k1) owns the highlighted result. The [worker](../../native/plugins/src/project_search.lua) verifies its ID, runs the selected callback and returns a proposal only after the command finishes. Keep the picker modal while that proposal is pending. Escape or Ctrl-C cancels it. Ignore additional selection and editing input during that interval.

Keep a compact, host-owned [fingerprint](../../src/platform/walk.c) of the saved bytes, exact path and descriptor identities. Verify the same target under the current visibility and private file rules. Stage an editor from those bytes or reuse an identical clean buffer. Validate cursor bounds before updating history. Preserve the destination editor until publication and release it on any failed check. The query arena owns target strings and stamps through dismissal. Copy persistent values into their destination owners.

**Batch G.18.** Keep one [picker](../../src/plugins/project-picker.k1) per command. The editor owns query edits and the 100 ms delay. The [Lua adapter](../../native/plugins/src/project_search.lua) keeps guest callbacks and reports their output count and status. Only K1’s scanner can supply a displayed line or preview. A query edit releases its scanner, matcher and stored rows. Drain a late reply against the old sequence before submitting a new one.

Compile the [line matcher](../../native/search.rs) once per search. Limit each poll to a bounded scan, yielding on the first match. Return byte columns for file locations and scalar ranges in the clipped detail. Apply [directory ignore rules](../../src/platform/walk.c) through the same descriptors used for traversal. Compare private file identity even after a rename or atomic save.

**Batch G.17.** Map a left press using [pane bounds](../../src/window.k1) and the renderer’s clipped segments. [Focus the pane](../../src/cli/workspace.k1) before requesting a symbol action. A focus swap preserves the same two stable window identities. The [worker](../../native/plugins/src/breadcrumbs.rs) checks the pair and the previously published symbol. The [host](../../src/plugins/breadcrumb-jumps.k1) queues a cell and identities, never views into outline or label storage. It resolves the cell at send and reply and permits only the verified selection in the focused file.

**Review correction.** Keep Escape’s entry position separate from the undo cursor. Shared views keep the same transaction. On a document change, commit prior edits and let the destination [open its own transaction](../../src/editor/input.k1) on input. The editor owns whitespace cleanup through the usual update and notification path. A mouse action cannot supply replacement text.

**Batch G.16.** Keep one [stdio connection](../../src/language/server.k1) and at most two synchronized [visible documents](../../src/language/visible-documents.k1). Each document owns its previous text, version and diagnostic messages. Keep request IDs and the server process on the connection. A view change can reorder documents without closing them. Queue focus changes with document notifications until initialization completes.

Use [one pending outline per buffer](../../src/language/split-symbols.k1). Validate the entire group before scheduling either lookup. A document can remain current after focus moves. A rendered pair also needs the original window bindings, positions and dimensions. Retire only affected work when a file changes or disappears. New requests must never expand the startup path list. Preserve the existing single-pane and file-only envelopes.

**Review correction.** Bind queued cursor events to their original document and window. Skip expired notifications only for the breadcrumb listener. Resolve aliases once on initial open, then reject link substitutions during the actual descriptor open on initial reads and reloads in this mode. Keep both views when a reload returns identical bytes.

**Batch G.15.** Bind the [split grant](../../src/cli/README.md#split-pane-breadcrumbs) to one explicit Lua source and preserve the active window projection. Add its sibling only in a split. Two panes can share a document but must have different window IDs. Preserve both views independently through focus changes and buffer switches.

The worker keeps at most two trails. K1 owns the paired labels from publication through replacement or retirement. Validate both views and the complete reply before installing either half. Clip inside the pane’s outer bounds and derive document height, cursor and inlay ranges from the remaining rows. An empty trail reserves a row. Closing the bar releases both rows.

**Review correction.** Red stores the last cursor and viewport on a buffer when it leaves a pane. Keep that position independent from each visible view. Use the same editor update path for core and terminal inputs. The terminal additionally checks overlapping margins at motion, resize and focus boundaries. Preserve the core replay’s existing action boundaries.

**Batch G.14.** Share clipped segment geometry between [painting](../../src/ui/breadcrumbs.k1) and [hit testing](../../src/plugins/breadcrumb-jumps.k1). Capture the cell, view and plugin identity for each press. Resolve it again on delivery and on reply. A prior view can become stale even when the cursor eventually returns to the same position.

K1 owns the validated outline ranges, the destination and the cursor move. The [Lua worker](../../native/plugins/src/lua.rs) reconstructs the original action from its own bar, then captures one proposed location without a nested command. An exception, duplicate request, unexpected effect or mismatched location cancels the jump. Preserve the [grant boundary](../../phase95g14/abi.md) on reload. Leave ordinary document and symbol picker permissions unchanged.

**Batch G.13.** Bind the extra [symbol permission](../../src/cli/README.md#symbol-breadcrumb-permission) to the same explicit Lua owner. Reuse the document symbol decoder. Match provider replies to the current server request, window, owner generation, document revision and visit. Keep cursor movement independent from those checks. An edit, departure, rename, split or owner replacement retires outstanding work.

Keep the outline, fallback and labels in [barbecue.lua](../../reference/plugins/barbecue.lua). The worker filters by file and maps parents to one-based indices. [K1](../../src/plugins/symbol-chain.k1) ranks only containing ranges and stops on a missing, repeated or non-containing parent. Project the resulting indices back to the original Lua records. Strip action data before returning the displayed segments. See the [protocol](../../phase95g13/abi.md).

**Batch G.12.** Keep file breadcrumb projection separate from workspace commands. The [worker](../../native/plugins/src/breadcrumbs.rs) stages creation and updates, then publishes the current trail on correlated events. Registration permits the original action subscription, but no action dispatch. Preserve the script's deferred configuration and window callbacks. Document-symbol reads in a bar listener receive an unavailable result.

Keep a trail for each of the two possible window IDs even when painting is suspended during a split. A renamed file invalidates just that document’s guest cache. K1 validates the original IDs on the wire and owns the reserved row. Carry forward the destination scroll position only while the incoming buffer and view still match.

Measure whole strings for segment advances. When truncating, select a safe prefix or suffix by grapheme, measure the resulting string and inherit the first retained style for the leading marker. Keep the status and command line anchored to the terminal. See the [protocol](../../phase95g12/abi.md).

**Batch G.11.** Keep an inlay request bound to the file revision, visible rows, window, theme and live plugin generation. Cursor motion alone can preserve the result. Scroll, resize, edits and a temporary search viewport can invalidate it. Refresh the hint owner on otherwise silent jumps. Calculate the last visible logical line once for both snapshots and the renderer, including the extra Insert row after a final newline.

The [VM](../../native/plugins/src/inlay.rs) owns the original callbacks and stages activation requests until ready. An empty settings section still counts as configured. Keep only the newest callback. K1 owns server IDs, cancellation, timers, UTF-16 validation and the visible layer. Pass the worker just line numbers, colors, label parts, positions and kinds for this capability. Omit commands, edits, tooltips, locations and server paths from responses.

Budget both raw label bytes and formatted decoration text. Clip at whole graphemes if separators put the formatted layer over budget. A standalone zero-width cluster occupies one blank cell. Keep joined emoji and combining marks intact. See the [protocol](../../phase95g11/abi.md).

**Batch G.10.** Preserve a reference request's original file and UTF-16 position through any retries. Count a range as current if it spans the cursor's line in the same file. The Lua script uses inclusive line bounds and ignores column overlap. Keep the unfiltered sequence for processing batches. Only immediate responses with one eligible location authorize an automatic jump.

Use the [shared picker protocol](../../phase95g10/abi.md). Match the supplied label and parent, even when the parent is empty. Apply smart case before equality tiers. Keep preview state local to the dialog and honor custom actions first. For reference waits use the token spelling that Lua would compare. Preserve the typed token on progress events sent to a different owner. If the progress inbox fills, transfer one event per poll into the ordered callback queue. If that queue fills too, fail the reference operation and preserve pending events.

Keep the 4 MiB host frame and aggregate display budgets and the 512 KiB reply budget per worker update. Never send raw server errors to the guest. Detect the timeout condition locally before replacing the message.

**Batch G.9.** Keep workspace search separate from document access. Match only exact URIs constructed from existing startup files under the root. Omit unauthorized rows before delivering the response to Lua. Never open a server-provided path. When the selected file is already open, use the editor's existing in-memory document, including unsaved changes.

Bind the picker to one live generation and command. Keep the latest input sequence separate from the guest request ID, language server request ID and displayed list. Deliver the guest's timer callback after 100 ms without a new edit. An edit invalidates a superseded request immediately. Preserve the selected ID after replacement when possible. If Enter crosses a replacement, the chosen index belongs to the rows actually displayed.

Keep private rows in Lua. K1 owns the authorized target list, validates the worker's display and consumes a selection once. Discard expired callbacks on retirement. See [the protocol](../../phase95g9/abi.md) and [the review](../../phase95g9/review.md).

**Batch G.8.** Keep the entire outline exchange inside its original OpenPicker call. The worker keeps private selection data and transports up to 64 new display rows per tick. K1 checks the owner, request, call, handle, offset, timer, status and corresponding normalized targets. A repeated or unsolicited frame cannot advance the picker. Ordinary callbacks still use their own service channel.

The initial loading status uses the number of returned symbols. Subsequent loading states describe the retained prefix. The picker merges new matches into the active query and tracks the selected source row. When Enter arrives during a callback, preserve the choice made against the displayed rows. Recheck the registered process immediately before the cursor move. A pipe can survive its original owner. See [the batch protocol](../../phase95g8/abi.md).

Budget the private Lua copy separately from the compact wire projection. A label can appear in the row, its ID and the original selection data. Keep the wire limit unchanged even when private data needs more room.

**Batch G.7.** A request belongs to a single explicit Lua command, file identity, epoch and revision. Keep the server request ID separate from the command ID and nested call number. Read the server without blocking keyboard input. Cancel requests that lose authority. A completed, checked result belongs to the current document and remains usable when the server disconnects.

Normalize hierarchical symbols in preorder. Keep UTF-16 positions on the wire and verify both endpoints against the document. Retain only checked navigation targets in the request arena. Match the entire set against the picker, record the user's original selected index, and consume that selection before a jump. Keep symbols separate from the byte-oriented split operation. A grant to request an outline gives no general edit or workspace authority.

For presentation, reserve coordinate space before choosing an annotation. Measure icons in cells and calculate tree guides before filtering. Only the label participates in fuzzy scoring. The score-only implementation adapts fuzzy-matcher 0.3.7 in K1 under its [MIT notice](../../native/FUZZY-MATCHER-LICENSE). See [the protocol](../../phase95g7/abi.md).

**Batch G.6.** Keep token types intact when combining pending reports. Within a bounded drain, flush the report for the same token before begin or end. Deliver unrelated reports at the end of the drain. Apply backpressure before reading a frame that cannot fit. Reserve space for unrelated callbacks and keep user input responsive.

Use the shared startup path check for progress and viewport grants. A grant belongs to one path and active generation. Keep the server's message contents private to the selected listener. Derive the client label from the first document's language. Never accept client identity from a progress message.

Validate the text after the script combines title and message. If the composition exceeds the byte limit, keep a whole-grapheme suffix before sending it. The terminal still measures and clips in cells. Release old rows and timers with the generation. See [the protocol](../../phase95g6/abi.md).

**Batch G.5.** Tie the viewport grant to one explicit startup file. Resolve the recipient at delivery before copying the focused pane's logical lines and indentation in display cells. A handler may cache what it sees. Keep the grant distinct from document edits, ordinary command snapshots and agent invocations.

The guest stages named layers and returns a bounded set with a correlated event reply. Validate the entire set before changing the drawing. Bind it to the worker generation and view, including a counter for departures followed by a return to identical coordinates. Copy accepted text into the drawing arena, then release it on replacement or invalidation. Paint through the existing grid. See the [viewport protocol](../../phase95g5/abi.md).

**Batch G.4.** Keep the UI's decision to quit separate from resource release. Once the terminal has been restored, use one deadline for queued notifications, the exit hook and plugin cleanup. Signal handling stays in force through that cleanup. A stopped worker cannot own a write.

Capture metadata from the current workspace, preserving original indices and buffer-relative grapheme positions. K1 constructs both the metadata and the expected clean subset. Only the granted guest generation sees the first. A successful acknowledgement permits K1 to commit its own subset with existing storage checks. Keep the stored key scoped to the physical directory and never grant a command arbitrary access to that namespace. See [the protocol](../../phase95g4/abi.md).

**Batch G.3.** Keep explicit file arguments separate from opened buffers. Give a startup plugin one typed ready invocation tied to a live generation. The only additional reads during readiness are its scoped settings and owner data. The worker checks that a restore refers to its saved value. The editor independently validates the entry key and reads the authoritative snapshot from its own storage.

Stage clean editors and retain their paths independently of the request and reusable read buffer. Validate each path against the working directory without following aliases. Record the loaded settings and state identities from the actual descriptors. A path check alone misses a rename. Recheck worker liveness, input and scratch eligibility before handing ownership to the workspace. See [the boundary revision](../../phase95g3/review.md).

**Batch G.2.** Document search belongs to the workspace. The draft holds an original view and a byte caret. The [cache](../../src/editor/search.k1) copies the term and stores match offsets, never a borrowed document. A replacement buffer can reuse both the ID and the revision, so discard the cache explicitly on reload. Recheck byte positions against the current grapheme map. Keep rendering read-only and paint only the focused pane.

A search event has a public payload and, when required, an owner-authorized copy containing the term. Select the payload at delivery after resolving the generation. A clear request belongs to the committed search that produced the callback. Opening a draft does not supersede the old term. Cancelling a draft can restore it. Committing a new term invalidates the old request. [The review notes](../../phase95g2/review.md) record the timing and count limits.

**Batch G.1.** Carry the identity of an active picker through action handling. The command and generation identify the owner. The original call number identifies the handle that can resume keystrokes, even across intermediate requests. Keep copied typeahead and paste in the dialog arena and discard it when the picker retires. A replacement confirmation must start empty. The [action revision](../../phase95g/review.md) covers absent selections and callback copies.

Use an open buffer's path for identity only. The granted renderer borrows one live line for a frame. Opening a split converts the UTF-8 byte column through the target buffer's existing position map. Preview a palette without changing settings. Commit a session theme only on a correlated user choice.

**Batch F.** Tie the session to either the user or the exact initiating plugin generation. Reject stale session, turn and call IDs before decoding tools. An approval retains its own copy of the offered bytes. Check the provider process, active file, revision, path policy and on-disk preimage again before accepting. The typed command epoch and the active file lifetime serve different purposes. Completing a command can leave a read valid, while leaving the file invalidates it even after returning.

Read pages use one-based lines and preserve terminators. Tool positions use zero-based UTF-16. Resolve edits against one immutable source. Reject coincident insertions for agent edits and keep LSP's separate rule. Record changed line runs in one editor transaction and remap the cursor and viewport through those runs. A failed final save may leave an undoable dirty edit. Keep that outcome visible.

**Batch E.** Bind timers, process streams and file queries to the originating generation. Look up the owner again on delivery. A name can be reused after reload. Queue due timers without making them irrevocable until the callback reaches the head. Drain output under backpressure and account for bytes at the transport before discarding oversized lines. Retain the process group ID until the leader is waitable and its group is stopped.

Pass only an exact startup-approved argument vector. Keep a separate file grant per command. Traverse relative names through open directories. A denied request is distinct from a failed listing of an allowed path. Preserve UTF-8 byte columns in file locations and scalar offsets in previews. See [service details](PARITY.md#batch-e-services).

**Batch D.** Keep the dialog arena separate from the request buffer and frame arena. Copy only what the UI needs. Never retain a pointer into the movable registry or dispatch queue across input frames. On dismissal resolve the generation, command ID and call number again. Keep the original grant, document binding and remaining deadline. Discard pending answers on owner retirement.

The worker maps the original row index back to its Lua item. Labels can repeat. A display row may carry a search path, annotation and detail, but arbitrary row data stays in the worker. Render and navigate the composer with the same cell-width layout. Keep byte offsets for the draft and move between grapheme boundaries. On cancellation preserve the exact number of Lua return values. Use the [dialog protocol](PARITY.md#batch-d-dialogs).

**Batch C.** Treat a package root as a handle owned by one staged load. Keep manifest parsing and VM execution in the worker. K1 chooses which files may be read, validates the module name again, caps cumulative source bytes and closes the root even on a rejected candidate. A fresh read-only invocation can only replay already loaded module text.

Use an explicit load step for each stream transition. Never consume an export as an ordinary callback. Keep the old registration until the replacement is ready. Copy owner IDs and paths to the generation arena. The session owns the last committed storage bytes. Decoded values borrow one request frame. Preserve JSON null separately from absent state. See [the revised protocol](PARITY.md#batch-c-protocol-revision-2).

**Batch B.** Keep stable buffer IDs distinct from zero-based document indices and positions in the recency list. Treat a captured view as invocation-time data and a live query as a request to the current owner. The editor validates both the grant and the originating generation. A switch performed by that exact command can advance its own binding. An intervening user switch invalidates it.

Preserve callback suspension points. A blocking query takes its answer before queued callbacks run and resumes after them. Keep numeric request IDs with callbacks. Treat buffer metadata columns as UTF-8 bytes, cursor positions as grapheme indices, display columns as cells and LSP columns as UTF-16 units.

Follow [the Red porting rules](../../MIGRATION.md#idiomatic-k1-for-red). Use the guest only for script execution and type conversion. K1 owns request identity, grants, snapshots and document state. Requests are valid only for their originating generation and command. Decode an entire batch before touching history. Use Unicode scalar positions for plugin documents, UTF-16 positions for LSP and graphemes for display. Save and undo use the same editor paths as normal input.

**December 22 review.** Validate all preimages against the submitted revision. A right-hand replacement can form a CRLF and change the effective end of a left-hand range. Resolve the effective range before testing unchanged bytes or calculating the resulting length. Use lexical normalization only to identify an already open document. Never use that match to authorize a filesystem operation.
