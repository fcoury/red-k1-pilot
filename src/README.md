# Red editor core

The executable starts at [main.k1](main.k1#L977). Its [workspace](cli/workspace.k1) manages open files and routes terminal commands. Each buffer keeps an [editor](editor.k1) with independent history. This type owns the current file buffer, window manager, configuration, mode and keyboard state. K1 collects companion methods in the same module, so the methods in [editor/vim.k1](editor/vim.k1) and [editor/helix.k1](editor/helix.k1) both operate on this editor.

## Follow a keypress

1. [Input](cli/input.k1) decodes a terminal event. [Commands](cli/commands.k1) routes edits to [app.k1](app.k1), which receives a typed key, layout change or resize. The host validates its input before calling `editor.update`.
2. [editor.k1](editor.k1) dispatches editing keys to Vim or Helix. [Motions](editor/motions.k1) use [grapheme positions](editor/positions.k1).
3. [buffer.k1](buffer.k1#L76) converts a replacement to scalar offsets. [The history session](history/session.k1) applies the edit to [document storage](storage/document.k1) and records what undo needs.
4. [window.k1](window.k1) follows changed ranges in the other pane and prepares scroll positions. [wrap.k1](wrap.k1) handles display rows. Each view stores a buffer ID, cursor, column goal and scroll offsets. A split shares the buffer and undo tree.
5. [app.k1](app.k1#L20) returns a display value. The host may skip painting or call [render](ui/render.k1) repeatedly. The resulting [grid](ui/grid.k1) includes the [status row](ui/status.k1).
6. The [native painter](cli/paint.k1) writes changed rows. For comparison, the [preview adapter](../migration/drivers/screen/driver.k1) writes the frame. The [keyboard adapter](../migration/drivers/keyboard/driver.k1) consumes the same event API and reports the state without rendering.

```mermaid
flowchart TD
    Host[Host adapter] -->|Typed event| E[Editor]
    E --> W[Window manager]
    E --> B[File buffer]
    W --> L[Left view]
    W --> R[Right view]
    L -. Buffer ID .-> B
    R -. Buffer ID .-> B
    B --> H[History session]
    H --> T[Undo tree]
    H --> D[Document]
    E -->|Prepared display| U[Renderer]
    U -->|Grid| Host
```

## Follow a directory panel

1. [Registration](plugins/registry.k1) matches one existing file grant to the directory command and panel listener. [The scanner](platform/walk.c) checks the resolved root before opening it.
2. [The directory query](plugins/file-queries.k1) sorts entries and retains the checked listing. The [Lua adapter](../native/plugins/src/tree.lua) verifies that the guest returned the same ordered model.
3. [The panel](plugins/directory-tree.k1) copies labels before releasing the query. [Selection](plugins/workspace-view.k1) and [drawing](ui/workspace.k1) reuse the workspace and grid. Focus stays with the panel until the guest acknowledges close.

## Follow GitDashboard (fixture only)

1. [Registration](plugins/registry.k1) checks the direct startup command. [The reader](plugins/history-reader.k1) accepts one exact [status request](plugins/git-status.k1).
2. [Plugin services](plugins/services.k1) own the job, deadline and cleanup. The [native launcher](platform/jobs.c) pins the disposable directories and returns the complete NUL-delimited output after a successful exit.
3. [The shipped parser](../reference/plugins/git/status.lua) classifies changes. [Its dashboard](../reference/plugins/git/dashboard.lua) builds the sections and labels. The [worker](../native/plugins/src/history.lua) passes only those rows to the shared [selection model](plugins/workspace-view.k1) and [renderer](ui/workspace.k1).

## Follow AgentHistory

1. [Registration](plugins/registry.k1) binds the history command to the granted startup generation. The [worker](../native/plugins/src/history.lua) keeps the guest's row data and dispatches only supported workspace actions.
2. [History](plugins/history.k1) projects the existing undo tree. [Preview generation](plugins/history-preview.k1) reads recorded replacement images and edit-time line numbers. The [shipped script](../reference/plugins/agent/history.lua) supplies the labels, filter, selection and detail.
3. [The history reader](plugins/history-reader.k1) checks ownership and call order. [Workspace selection](plugins/workspace-view.k1) and [rendering](ui/workspace.k1) operate on rows and detail lines owned by the [current dialog](plugins/dialog-host.k1). The next update or close releases that view.

## Follow Ctrl-E in Find in Files

1. [Input](cli/input.k1) recognizes Ctrl-E only when the active picker can toggle both hidden and ignored files.
2. [The filter plan](plugins/project-hidden.k1) derives both new values from the previous hidden flag. It preserves input order when Alt-H and Ctrl-E arrive while the worker is busy.
3. [The worker](../native/plugins/src/project_search.lua) validates the original guest binding and its single filter proposal. [The host](plugins/project-toggle.k1) confirms the result and saves the two changes together.

## Follow Alt-I in Find in Files

1. [Startup](main.k1) binds the ignored-file permission to one search command. [The decoder](cli/input.k1) distinguishes Alt-I from Tab.
2. [The picker](plugins/project-hidden.k1) queues filter actions. [The worker](../native/plugins/src/project_search.lua) invokes the original Lua callback and checks its proposal. [The host](plugins/project-toggle.k1) merges only confirmed changes.
3. [The scanner](platform/walk.c) reads ignore rules unless the authorized query requests ignored files. It still checks hidden paths and private files. The selected [target](plugins/project-open.k1) retains both flags and a file stamp. [Panel activation](plugins/project-panel-open.k1) rechecks the same policy.

## Follow Alt-H in Find in Files

1. [The input decoder](cli/input.k1) recognizes Alt-H and F6. [The editor](main.k1) routes them to a granted project picker.
2. [The filter plan](plugins/project-hidden.k1) tracks rapid changes. [The picker](plugins/project-picker.k1) invalidates rows and sends the latest query to [the worker](../native/plugins/src/project_search.lua).
3. [The filter owner](plugins/project-toggle.k1) checks the reply, merges confirmed preferences and publishes badges. The worker cannot grant hidden access by changing a setting.
4. [The file query](plugins/file-queries.k1) supplies visibility and private paths to [the native scanner](platform/walk.c). [Opening a result](plugins/project-open.k1) repeats the checks.

## Follow a wheel event in Project Search Results

1. The [settings reader](cli/settings.k1) parses `mouse_scroll_lines`. The [decoder](cli/input.k1) recognizes vertical wheel reports only while an eligible panel is visible.
2. The [workspace](plugins/project-panel-press.k1) checks the current panel and pointer cell. It leaves editor focus and pending input intact.
3. The [panel](plugins/project-panel.k1) shares scroll bounds and selection margins with keyboard paging. Only a later Enter or authorized double-click can request navigation.

## Follow a mouse press in Project Search Results

1. The [terminal loop](main.k1) enables mouse reports for visible panels or authorized breadcrumb clicks. The [decoder](cli/input.k1) converts a complete report into a zero-based display cell.
2. The [panel](plugins/project-panel-press.k1) shares its visibility check with the [painter](cli/paint.k1). It maps a hit below the title to an immutable row using the current scroll offset. The panel owns the previous row and timestamp.
3. A second press within 400 ms on the same result calls [the Enter handler](plugins/project-panel-open.k1). The same file, permission and cancellation checks apply. Unrelated header presses still use [breadcrumb navigation](plugins/breadcrumb-jumps.k1).

## Follow Enter in Project Search Results

1. The [panel](plugins/project-panel.k1) owns the displayed rows. With the extra opening grant, [each target](plugins/project-panel-open.k1) also owns the saved file stamp, name, ID and full byte position.
2. Enter freezes the selected row, originating pane and plugin identity. The [worker](../native/plugins/src/project_panel.lua) calls the shipped activation listener and checks its proposed location.
3. K1 checks the reply against the original row. [Project opening](plugins/project-open.k1) rechecks the file and stages a destination. Only a current, uncancelled request can publish it. The focused panel stays available for another jump.

## Follow Ctrl-Q in Find in Files

1. The [CLI](main.k1) checks the command grant. The [key handler](cli/commands.k1) reserves Ctrl-Q only in that project picker.
2. The [panel code](plugins/project-panel.k1) accepts only settled queries. The [Lua adapter](../native/plugins/src/project_panel.lua) calls the original export action and checks the layout, row order and labels.
3. K1 checks the acknowledgment, then copies labels from the host's matches into a dedicated arena. The [window manager](window.k1) reserves space for the panel. The [renderer](ui/project-panel.k1) borrows labels for one frame.
4. The [host](plugins/registry.k1) releases the snapshot on replacement, close, plugin retirement or shutdown. The [worker](../native/plugins/src/lua.rs) checks that closing the panel has no extra effects.

## Follow Alt-P or F4 in Find in Files

1. The [worker](../native/plugins/src/project_search.lua) checks the original action binding. The [input decoder](cli/input.k1) and [dispatcher](main.k1) route both keys to the active picker.
2. The [dialog](plugins/dialog-layout.k1) keeps the same marked result and recalculates how many rows fit. Its [preview](plugins/picker-locations.k1) borrows the selected line from the current scan.
3. A [preview request](plugins/project-preview.k1) captures the index, count, status and search phase while the guest rebuilds the items. The [project picker](plugins/project-picker.k1) checks the acknowledgment before resuming the scan or waiting for another key.
4. If the user opens a completed result during that exchange, [selection](plugins/project-open.k1) retains the chosen row and direction. Cancellation suppresses the pending open.

## Follow Alt-R in Find in Files

1. [Startup](main.k1) binds the toggle to an explicit project search command. The [input decoder](cli/input.k1) recognizes Alt-R only in its active picker.
2. The [picker](plugins/project-picker.k1) clears the current selection, cancels the old scan and sends the requested mode on the suspended dialog call.
3. The [worker](../native/plugins/src/project_search.lua) invokes the original Lua action. It validates the proposed filter flags, badge and immediate request. [K1](plugins/project-toggle.k1) verifies the response before committing the preference.
4. The [matcher](plugins/project-regex.k1) asks the [native bridge](../native/search.rs) for literal or regex byte ranges. Both modes use the same K1 scanner, preview, file checks and cursor placement.

## Follow Ctrl-H or Ctrl-L in Find in Files

1. The [host](plugins/dialog-host.k1) checks the command’s open permission and copies the current owner’s queries for the resolved project root into the dialog.
2. The [input decoder](cli/input.k1) recognizes the two shortcuts only in that picker. The [dispatcher](main.k1) keeps them out of a pending submission.
3. The [dialog](plugins/dialog-input.k1) saves the draft once, walks the list and invalidates the old selection. A replacement follows the same [query timer and scanner](plugins/project-picker.k1) as typing.
4. After a successful Enter selection, [project history](plugins/project-history.k1) updates both the raw picker list and the plugin’s trimmed list in one storage commit. A split updates only the latter.

## Follow Ctrl-S or Ctrl-V on a project search result

1. The [dialog](plugins/dialog-host.k1) checks both action descriptors against the startup grant. The [input handler](plugins/dialog-input.k1) records the direction and highlighted row together.
2. The [worker](../native/plugins/src/project_search.lua) saves a private copy of the completed results before the plugin sees them. It calls the original Lua action with the chosen item and query.
3. The [selection handler](plugins/project-open.k1) verifies the direction and reuses Enter’s file and history checks below. It rejects a third pane before staging a destination.
4. The [workspace](cli/workspace.k1) splits the window and focuses the destination. The source keeps its scroll position until refocused. [Cursor placement](plugins/queries.k1) handles short panes.

## Follow Enter on a project search result

1. The [picker](plugins/project-open.k1) requires an acknowledged result list for the current query. It freezes the selected row and sends the handle, query sequence, request ID, row index and result ID to the worker.
2. The [Lua adapter](../native/plugins/src/project_search.lua) runs the plugin’s selection callback. It returns the proposed location and remembered query. K1 compares every field with its retained row.
3. The [native scanner](platform/walk.c) rechecks the saved file under the project root. The [workspace](cli/workspace.k1) reuses a matching clean buffer or publishes a new one using those verified bytes. It never reopens the worker’s path.
4. The [location converter](plugins/project-open.k1) translates the verified byte column to a grapheme index. The editor retains the original pane and the source buffer’s undo history. [Plugin storage](plugins/storage.k1) holds successful query history per workspace.

## Follow a Find in Files query

1. [Startup](main.k1) binds one explicit Lua script and command to the project search grant. A [dialog](plugins/dialog-host.k1) owns the input and preview.
2. [Editing the query](plugins/dialog-input.k1) clears the previous view. The [picker](plugins/project-picker.k1) assigns a sequence and waits 100 ms from the last edit. The [Lua adapter](../native/plugins/src/project_search.lua) invokes the original plugin’s callbacks and correlates each request.
3. [The file query](plugins/file-queries.k1) advances a bounded [directory scan](platform/walk.c). K1 supplies one line at a time to a [compiled matcher](plugins/project-regex.k1). Returned byte ranges locate the original file position. Scalar ranges highlight the displayed detail.
4. K1 sends one first hit and the final list. [Rendering](ui/dialog.k1) uses the rows K1 retained after the matching callback. Editing or dismissing the query invalidates its results and releases its scan.

## Follow a click across panes

1. [Input](cli/input.k1) decodes terminal mouse coordinates. The [window manager](window.k1) maps the header cell to a pane and a local column.
2. [The workspace](cli/workspace.k1) focuses that pane first. [The editor](editor/vim.k1) preserves the original Insert position for Escape and keeps each file’s undo history independent.
3. [The hit test](plugins/breadcrumb-jumps.k1) uses the same clipped layout as the renderer. It checks the displayed chain against the file’s outline and queues the clicked cell and identities. The queue borrows no label text.
4. [The worker](../native/plugins/src/breadcrumbs.rs) checks both published views before dispatch to the Lua owner. K1 resolves the same cell again before accepting the exact symbol selection. A stale reply cannot move the cursor.

## Follow two symbol trails

1. [Startup](main.k1) records eligible files. [The workspace](language/visible-documents.k1) keeps at most two distinct visible documents synchronized over one language server connection. Two views of one file share its revision and outline.
2. [The request handler](language/split-symbols.k1) checks each requested buffer against its startup path, document ID and revision. Requests expire independently when a file leaves both views or its contents change.
3. [The worker](../native/plugins/src/breadcrumbs.rs) keeps the newest callback for each buffer. The [Lua plugin](../reference/plugins/barbecue.lua) selects a chain for each cursor, even when the two replies arrive out of order.
4. [K1](plugins/breadcrumbs.k1) checks both displayed views before publishing the two trails together. Job identity follows the file. A rendered label also depends on the window and cursor.

## Follow a split-pane file trail

1. [The workspace](cli/workspace.k1) tracks each window’s stable ID and view. Two views can show the same file at different cursor positions.
2. [The bar owner](plugins/breadcrumbs.k1) snapshots both windows for the authorized listener. The [worker](../native/plugins/src/breadcrumbs.rs) lets the original script render both, then returns the active and sibling trails together.
3. [Dispatch](plugins/dispatch.k1) ties the reply to the same live owner and views. K1 checks both bars before copying the labels into one arena. Closing a pane preserves the surviving trail.
4. [Window bounds](window.k1) reserve one row above each document. [Rendering](ui/render.k1) clips each trail inside its pane, leaves the divider visible and keeps the status line at the bottom.

## Follow a breadcrumb click

1. [The input decoder](cli/input.k1) collects an SGR mouse report and recognizes a left press on the top row. [The renderer](ui/breadcrumbs.k1) and hit test share the same clipped cells.
2. [The workspace](plugins/breadcrumb-jumps.k1) matches the cell to the displayed symbol and the active file’s checked outline. It queues the press for one plugin generation.
3. [The worker](../native/plugins/src/breadcrumbs.rs) validates the private segment ID and rebuilds the Lua action. [The Lua bridge](../native/plugins/src/lua.rs) captures a single location proposal until the handler finishes.
4. The editor checks the binding and destination again. [The picker’s placement code](plugins/symbol-picker.k1) converts the validated position into the document’s cursor coordinates and publishes the move.

## Follow a symbol breadcrumb

1. [The workspace](language/breadcrumbs.k1) checks the grant and asks the language server for the active file’s outline. It cancels obsolete requests and checks the plugin, file, revision and window again at delivery.
2. The [original Lua plugin](../reference/plugins/barbecue.lua) caches the outline. As the cursor moves, the [worker](../native/plugins/src/symbol_chain.lua) passes parent indices, depths and UTF-16 ranges to K1.
3. [K1](plugins/symbol-chain.k1) finds the deepest containing symbol and follows its parents. The worker returns those original records in outermost-first order. Moving within a file needs no further server requests.
4. [The bar](plugins/breadcrumbs.k1) validates the displayed segments and emphasizes the innermost symbol. A file remembers which revision has a completed outline so a theme preview can recolor the file icon at the right time.

## Follow a file breadcrumb

1. The [startup permission](plugins/viewport.k1) binds one Lua owner to its original script. [K1](plugins/breadcrumbs.k1) supplies active path components, window and document IDs, revision, cursor and theme information.
2. The [worker](../native/plugins/src/breadcrumbs.rs) stages the original plugin’s window bar. It keeps at most two recent trails so either pane can survive a split. A callback can return a cached trail only for the matching window and displayed path.
3. The [dispatcher](plugins/dispatch.k1) correlates the response and checks that the worker is still alive. K1 owns row reservation and reflows the active file through the existing [window manager](window.k1). The updated viewport also drives indentation guides and inlay hints.
4. The [grid](ui/breadcrumbs.k1) borrows the segments for one frame, measures whole strings in display cells and clips the left edge at a grapheme boundary. The document and status line keep their own coordinates.

## Follow an inlay hint

1. The [grant](plugins/viewport.k1) provides visible line numbers and two theme colors to one Lua owner. [Snapshot construction](plugins/snapshots.k1) follows the same displayed rows as the grid, including a new final line while inserting.
2. The [worker](../native/plugins/src/inlay.rs) retains the latest guest callback. The [host](plugins/inlay.k1) checks the requested range and associates it with the file revision, plugin generation and focused view.
3. The [language client](language/inlay.k1) submits the request without blocking the plugin queue, validates UTF-16 positions and forwards only the fields used by the script. A view change cancels obsolete work. The guest uses the existing timer service to request a refresh.
4. [Rendering](ui/render.k1) borrows the current annotation layer for a frame and appends text after the last segment of each line. The buffer, cursor and undo history remain independent of the layer.

## Follow a reference lookup

1. The [command grant](plugins/registry.k1) names one startup owner and command. [The search](plugins/workspace-symbols.k1) pins the cursor in UTF-16 units, the active view and authorized buffer revisions.
2. [Progress tracking](language/progress.k1) lets the host wait for indexing and resume when the final token ends. The [request loop](plugins/workspace-symbol-timers.k1) assigns a new server ID on retry and keeps the original position.
3. [Reference decoding](plugins/references.k1) verifies each known range before the [worker](../native/plugins/src/workspace_symbols.lua) calls the original Lua handler. Only the host has access to buffer text for the preview.
4. K1 independently checks the guest’s decision to close, jump or display a list. [Navigation](plugins/workspace-symbols.k1) accepts only the one authorized target or the row the user selected. A later edit, file switch or plugin retirement invalidates the operation.

## Follow a workspace symbol search

1. [Startup](main.k1) records which file arguments opened existing buffers under the root. The [command grant](plugins/registry.k1) authorizes a particular startup script and command.
2. The [worker adapter](../native/plugins/src/workspace_symbols.lua) keeps Lua callbacks and private rows with the open picker. [The host](plugins/workspace-symbol-timers.k1) submits the empty query and invalidates previous work on every edit. It keeps locally filtering the displayed rows while the guest's 100 ms timer runs.
3. [Result validation](plugins/workspace-symbol-results.k1) matches known URIs before passing data to Lua. The file, revision, range and location stay bound to checked targets. The original plugin selects which kinds to show.
4. [Selection](plugins/workspace-symbols.k1) remembers which result set the user saw. A pending replacement cannot redirect the jump. The normal buffer and cursor APIs perform navigation after a final identity check.

## Follow a document symbol selection

1. [Command dispatch](plugins/workspace.k1) binds the exact command to the active buffer and revision. [The VM](../native/plugins/src/bindings.lua) issues a nested `DocumentSymbols` call.
2. [The pending request](plugins/symbol-flow.k1) owns a copy of the file identity across editor turns. The [language client](cli/tools.k1) continues to process server messages and checks the request ID.
3. [Normalization](language/symbols.k1) flattens the response in preorder and checks UTF-16 ranges. Lua retains the original symbols. The [picker](plugins/symbol-picker.k1) verifies each displayed target and the [scorer](plugins/symbol-score.k1) ranks the labels.
4. Enter returns the original row index. The [navigation check](plugins/symbol-picker.k1) requires that exact selection, URI and revision before moving the cursor. Escape, retirement or stale input cannot authorize a jump. Document editing stays under the existing editor.

Above 64 entries, the original script opens an empty picker and schedules zero-delay timers. The [dialog adapter](../native/plugins/src/dialogs.lua) keeps the selection data private and submits at most 64 new display rows per tick. [Batch validation](plugins/symbol-batch.k1) checks the request, timer, offset and original targets before showing the rows. The [picker](plugins/dialogs.k1) merges new matches into the current filter. It keeps the selected source row when a better match appears. The [input handler](plugins/dialog-host.k1) records a choice made during an outstanding update against the rows the user saw.

## Follow a progress notification

1. The [language client](language/server.k1) advertises work-done progress. The [workspace](cli/tools.k1) acknowledges token creation and drains up to 32 messages per poll.
2. [Progress delivery](language/progress.k1) derives the client name from the first document's language. It combines reports for the same token within a batch and sends pending reports before that token begins or ends.
3. The [worker](../native/plugins/src/progress.rs) supplies activation metadata and stages drawing changes. The original Lua plugin tracks tasks, schedules timeouts and selects the lines to show.
4. [Overlay rendering](plugins/progress-overlay.k1) validates the response, copies the complete set and clips by display cells. The [registry](plugins/registry.k1) drops the drawing, outstanding progress and timers when that generation retires.

## Follow a guide from motion to paint

1. [Events](plugins/events.k1) compare the old and new views. [Dispatch](plugins/dispatch.k1) checks the selected generation before attaching a [viewport](plugins/viewport.k1). [Snapshots](plugins/snapshots.k1) measure indentation in display cells.
2. The original Lua script selects scopes and colors. The [worker](../native/plugins/src/viewport.rs) stages named decorations and filters the reply to the active buffer and visible lines.
3. [Guide handling](plugins/guides.k1) checks request identity, view and revision before copying the complete set into its own arena. A new set, a changed view or retirement releases that arena. [Rendering](ui/render.k1) borrows it for a frame. The document and undo history stay untouched.

## Follow session startup

1. [The CLI](main.k1) records the file argument count and restore grant before creating a scratch buffer. The editor tracks the device and inode of the settings and private state files when reading them.
2. [The registry](plugins/registry.k1) queues `editor:ready` for one generation. [The guest](../native/plugins/src/bindings.lua) runs its ready handler in a task, so a configuration read can yield and callbacks can run. [Storage](plugins/storage.k1) resolves the owner from the live registration.
3. [The worker](../native/plugins/src/lua.rs) checks the submitted snapshot against the one read in this ready turn. The editor receives only the entry key. [Restore](plugins/restore.k1) reads the stored data again, [validates its shape](plugins/restore-snapshot.k1) and checks the startup grant, scratch state and pending input.
4. [The native reader](platform/walk.c) opens eligible direct children. K1 constructs ordinary file buffers and views off to the side. If the worker is still current and the initial buffer is still unused, the workspace takes ownership of the staged editors. Otherwise the stage releases them.

## Follow an exported result across a restart

1. [Project Search](plugins/file-queries.k1) retains the first hit's file stamp when saving is authorized. The [results panel](plugins/project-panel.k1) takes its own copy of the location and stamp at export. A later picker query cannot replace them.
2. [Session save](plugins/session-save.k1) checks the exit acknowledgment before [adding eligible metadata](plugins/project-panel-save.k1) alongside the ordinary snapshot in one commit.
3. [Startup](plugins/restore.k1) restores the file as before. With separate panel permission, [row validation](plugins/project-panel-restore.k1) checks the saved location and file stamp before releasing current text.

## Follow a restored search row

1. [Session restore](plugins/restore.k1) stages a visible intent after restoring a clean document. The [queue](plugins/dispatch.k1) targets the original project plugin generation.
2. [The panel restore code](plugins/project-panel-restore.k1) checks both owners, state, physical root, file and UTF-8 byte position before releasing the row. The [worker](../native/plugins/src/project_panel.lua) runs the original listener and checks the resulting panel calls.
3. K1 repeats the checks before placing the row in the existing [results panel](plugins/project-panel.k1). No navigation targets are attached. The editor retains focus.

## Follow session shutdown

1. [The terminal loop](main.k1) distinguishes an accepted quit from EOF, interruption and failed startup. It restores the screen and terminal settings before any session write. Signal handlers stay active until the editor has reaped its children.
2. [The shutdown handler](plugins/session-save.k1) drains pending work, including save events, within a shared deadline. The grant belongs to one explicit startup generation. A reload cannot transfer it.
3. [The snapshot builder](plugins/capture-snapshot.k1) collects eligible metadata and prepares the expected clean subset. The [Lua worker](../native/plugins/src/lua.rs) runs `before_exit` and checks the proposed `latest` write. A successful hook returns an acknowledgement.
4. K1 checks the generation, response and deadline again. [Private storage](plugins/storage.k1) commits the host's filtered value under the owner and physical directory. A changed state file fails the checked write. [The process adapter](platform/services.c) observes the same deadline while stopping plugin workers.

## Follow a search

1. [The command dispatcher](cli/commands.k1) starts a draft from a Vim Normal-mode key. [The search prompt](cli/search-input.k1) edits UTF-8 text at grapheme boundaries. [The workspace](cli/search.k1) retains the original view, committed term and direction independently of disk search.
2. [The matcher](../native/search.rs) returns nonempty byte ranges. [K1 navigation](editor/search.k1) caches offsets by file, revision and pattern. The [renderer](ui/render.k1) borrows the ranges for one frame and colors only the active pane.
3. [Plugin delivery](plugins/search.k1) sends a highlight notification before the corresponding movement. The unchanged Lua plugin asks the host to clear highlights after an ordinary motion or an Insert transition. A new committed search invalidates any outstanding clear for the old one.

## Follow a language command

- [Workspace tools](cli/tools.k1) poll the active job between input events. [Directory traversal](platform/walk.c) yields saved paths. [Search](language/search.k1) owns the query and rows until the next search or cancellation. Navigation checks the matched bytes in the current buffer before moving.
- [Syntax](language/syntax.k1) stores token tags in the file's revision arena. Changing the filename can change the language even when the document stays the same.
- [The process adapter](platform/services.c) owns the pipes and queues bytes. [The language server client](language/server.k1) owns requests and diagnostics. [Document notifications](language/notifications.k1) copy document images until the server announces its sync and save settings.
- [Edit validation](language/edits.k1) checks the entire UTF-16 range list against the same revision. The editor applies the resulting text through the existing buffer and history in one operation.

## Follow an agent edit

1. [Agent commands](agent/commands.k1) distinguish the user from a granted Lua command. [Session dispatch](agent/session.k1) checks the session, turn, request order and live owner. The [transport](platform/services.c) starts a trusted provider only on demand.
2. [The approval path](agent/approval.k1) checks the granted target, live revision, file permissions and previous read. [The tool parser](agent/files.k1) converts zero-based UTF-16 ranges into byte ranges on a single input. A write is still only a proposal at this point.
3. [The preview](agent/preview.k1) quotes the changed bytes and divides long proposals into pages. A decision belongs to one session, turn and tool request. K1 rechecks the provider and document before returning text or applying an edit.
4. [Line changes](editor/line-hunks.k1) preserve the visible text position. One [editor transaction](editor/input.k1) records the session and turn in [history](plugins/history.k1). The normal [workspace save](cli/workspace.k1) checks disk bytes. Undo uses the same history as a keyboard edit.

## Follow a local service

1. [Startup](main.k1) parses explicit grants. The [registry](plugins/registry.k1) binds file permissions to one Lua command and one generation. [Tool grants](plugins/services.k1) pair an owner and alias with an absolute executable and its full argument vector.
2. [The worker](../native/plugins/src/services.lua) retains Lua callbacks. The editor [validates nested requests](plugins/documents.k1) and owns the deadlines, process handles and query arena. A timer ID or process ID only identifies a resource of its original generation.
3. [The scheduler](plugins/services.k1) queues due callbacks and line events. [The native port](platform/jobs.c) captures stdout and stderr separately, counts raw bytes and reaps the child. New input continues through the terminal loop.
4. [File queries](plugins/file-queries.k1) walk an explicit root through [open directory handles](platform/walk.c). Plugin and keyboard searches share [the literal matcher](language/search.k1). Each search retains its own progress. Highlight offsets count Unicode scalars in the displayed snippet. Locations count UTF-8 bytes in the line.

## Follow a dialog

1. [The Lua SDK](../native/plugins/src/dialogs.lua) keeps the original items and handlers. [The worker](../native/plugins/src/bindings.lua) drains ready callbacks and waits for the last requested dialog. A replacement silently releases the earlier continuation.
2. [K1 dispatch](plugins/dispatch.k1) checks the owning generation and request. [Dialog state](plugins/dialogs.k1) owns copies of the display data. [The host](plugins/dialog-host.k1) saves the remaining execution budget while the user decides.
3. [Input handling](plugins/dialog-input.k1) consumes keys and paste while the prompt has focus. [The renderer](ui/dialog.k1) paints over the grid and uses the same [wrapped lines](plugins/dialog-layout.k1) as vertical movement. The document remains unchanged.
4. On dismissal the host checks the owner, call number and current file again. A selected row returns its original index. The command resumes with its existing permissions. For example, [InsertNote](../examples/dialogs/notes.lua) submits a revision-checked edit through the existing document API.

### Follow a picker action

- [Open locations](plugins/picker-locations.k1) resolve a path against the granted list of open buffers. The renderer borrows the selected line for one frame. Splits reuse the normal workspace layout and convert byte offsets to cursor positions.
- [The input queue](plugins/picker-input.k1) holds keys and copies pasted text while Lua responds. Only a matching continuation of the same picker can consume those events. A replacement prompt starts empty.
- [The painter](cli/paint.k1) uses the highlighted theme for the current frame. The workspace updates its session theme only after the user accepts. Later Lua invocations read the committed setting.

## Follow a package reload

1. [Startup](main.k1) expands explicit plugin paths. [Package resolution](plugins/packages.k1) maps dotted Lua names to relative files. The [platform adapter](platform/packages.c) opens the files under a pinned directory descriptor.
2. [The load state machine](plugins/lifecycle.k1) stages a worker with one deadline. The worker [decodes the manifest](../native/plugins/src/package.rs), prepares the entry and caches [the imported modules](../native/plugins/src/modules.rs). K1 supplies the source bytes and checks the owner and engine.
3. For a replacement that needs state, K1 reserves the previous worker after preparation. Its export goes to the new worker for activation and import. The [registry](plugins/registry.k1) checks the catalog for conflicts before swapping generations. A rejected candidate loses its worker and directory handle.
4. [Owner storage](plugins/storage.k1) lasts until editor shutdown unless the user selects a state file. This storage survives plugin replacement independently of the optional export hook.

## Follow a plugin command

1. [The workspace](plugins/workspace.k1) resolves the command against [active registrations](plugins/registry.k1). Agent invocations also require a matching grant. The workspace takes a copy of buffer IDs and dirty flags at request time.
2. [Dispatch](plugins/dispatch.k1) queues each call for the exact plugin generation that accepted it. Unloading or replacing that generation invalidates queued calls for it. The main loop continues handling input.
3. [The protocol](plugins/protocol.k1) sends a framed message to a separate [worker](../native/plugins/src/main.rs). The [Lua](../native/plugins/src/lua.rs) and [Husk](../native/plugins/src/script.rs) adapters run the callback. An agent invocation uses a fresh Lua VM.
4. K1 checks the reply ID and validates every effect before updating the message log and notice. Failure markers get their owner from the registry.

## Follow a document edit

An explicitly authorized Lua command can make nested [document requests](plugins/documents.k1). Its worker waits for each answer while the terminal loop continues processing keys. K1 checks the originating command, plugin generation and active document before accepting an edit. An agent tool cannot use this channel.

[Range validation](plugins/edit-requests.k1) resolves every endpoint in Unicode scalars against one revision. [The editor](editor/input.k1) wraps the replacements in one transaction. [The file buffer](buffer.k1) applies them from right to left and rebuilds its display index once. The [history node](history/edits.k1) owns copies of the plugin name, generation, transaction ID and label. A plugin can request undo only for its own latest transaction.

## Follow a workspace query

1. [The registry](plugins/registry.k1) checks the exact command grant. [The workspace](plugins/workspace.k1) attaches [captured views](plugins/snapshots.k1) only for an authorized Lua invocation. Agent requests retain the earlier restricted snapshot.
2. [The worker](../native/plugins/src/bindings.lua) exposes that capture through `ctx.snapshot`. A live query such as `ctx.editor.info()` crosses the channel and reads [current K1 state](plugins/queries.k1). Earlier callbacks run before the waiting command resumes. Each callback gets a payload and matching numeric request ID.
3. [Document resolution](plugins/documents.k1) matches open paths lexically. A snapshot of another buffer leaves focus alone. Selection by ID and targeted edits use the same switch path as the native commands. An unrelated switch invalidates the pending request.
4. [Event delivery](plugins/events.k1) captures payloads at dispatch and queues them by generation. [History](plugins/history.k1) reads the existing trees. A workspace-wide sequence number preserves commit order when edits alternate between files.

## Lifetimes

- The host owns terminal I/O, event decoding and output. Construction copies the UTF-8 document and label. Release the editor once after the last event.
- The buffer owns the grapheme index and the session owns document versions and history. Edits and replay invalidate views into the old index. The active cursor lives in the focused view. History keeps before and after positions for replay.
- A display copies view geometry and borrows the label and text index. Finish using it before the next mutation or editor release. Grid storage and formatted labels expire when the frame arena resets. Glyphs can borrow the text index and expire earlier.
- `editor/` and `ui/` contribute files to the parent module. [The build manifest](build.k1) imports `history/`, `storage/`, `text/` and `paste/` as separate modules. The Unicode archive still supplies segmentation, width and line-break data.

## Build and test

Use the [native guide](cli/README.md) for prerequisites. The build script stages the locked text archive and compiles [the POSIX port](platform/host.c). The same source module is imported by the earlier comparison adapters.

```fish
env -u NO_COLOR ./scripts/build.sh
env -u NO_COLOR k1 check src
env -u NO_COLOR k1 test src --debug
env -u NO_COLOR k1 test src --optimize
./bin/red-k1
```

[The migration guide](../migration/README.md) covers the Rust comparisons. The native workspace can open several files and show up to two panes. Reading and saving belong to [the file adapter](cli/files.k1). Editing, replay and display remain in the core.
