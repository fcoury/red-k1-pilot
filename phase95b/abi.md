# Phase 9.5B · Workspace API

Use the [existing request framing and expiry rules](../phase95/abi.md). Add a separate, repeated `--grant-workspace OWNER/COMMAND` option for an **ordinary Lua command** on the named plugin. Require a host and validate grants just like document grants. Never widen the old grants. The K1 editor owns the permissions, document generations and request sequence. Only the editor may route or mutate files. The worker has no direct editor or filesystem handle.

## Requests

The worker sends `{"id":2,"call":1,"method":"GetEditorInfo","params":{}}`. For new methods use `{"id":2,"call":1,"response":{"ok":true,"value":DATA}}`. DATA is the actual table below, JSON null for no selection or execute success. An error response has `ok=false` and `error`. Use `Workspace access denied` for unauthorized new calls. Keep Phase A envelopes unchanged for DocumentSnapshot, DocumentApply and DocumentUndo. A workspace grant also allows these three methods on already open files. Snapshot leaves focus unchanged. Use the existing select path for an edit or undo, rebind the remaining calls from that same command to the newly active buffer, and reject intervening user changes. Never rebind unrelated queued calls.

| Method | Named params | Projected DATA |
| --- | --- | --- |
| GetEditorInfo | none | buffers, cx, cy, size, vtop, vleft, skipcol, vx, wrap |
| GetBufferText | optional start_line, end_line | text including original endings, zero-based lines, exclusive end, clamped. Missing or negative bound uses its default. |
| OpenBufferById | id | null. Select by one-based stable buffer ID, missing ID leaves selection alone. |
| GetCursorPosition | none | x, y in graphemes and lines |
| SetCursorPosition | x, y, optional jump | null. Clamp to valid normal positions. |
| GetCursorDisplayColumn | none | column, y. Use the editor tab and grapheme policy. |
| GetSelection | none | null or start and end with x, y plus buffer_index and mode |
| GetTextDisplayWidth | text | width. Controls including tabs are zero cells. |
| CharIndexToDisplayColumn | x, y | column. Sum scalar widths as in unicode_utils.rs. |
| DisplayColumnToCharIndex | column, y | index. Return the scalar containing the column. |
| GetWindows | none | windows array in layout order. Stable zero-based id, window_id, active, buffer_index, file, buffer_path, document_id, revision, cursor with x,y,lsp_character, viewport with left,top, pane bounds and content geometry. |
| GetViewportLayout | none | buffer_index, window_id, file, dimensions, content width and start, line_count, revision, cursor, scrolling and visible rows with line and text. Use actual grid and wrapping. |
| GetEditorState | none | version 2, current_buffer_index, buffers in stable order with index, path, dirty, cursor and viewport_top. Include active_window_id under window_layout. |
| EditHistory | optional scope | scope (buffer or workspace), total and entries. Include index, current, label, origin, transaction_id and ancestry. Preserve plugin metadata, file and buffer_id for workspace, newest first for workspace, node order for buffer. |

Editor info buffers have stable one-based id plus name, path, display_path, dirty, conflict, active, alternate, line and column. Order by most recently used, ties by opening order. Document and event buffer indices are zero-based. Only if workspace-granted, the invocation frame also carries `info` as GetEditorInfo data, `windows` as GetWindows data, `viewport` as GetViewportLayout data, frozen at invocation. These back ctx.snapshot.info(), ctx.snapshot.windows(), ctx.snapshot.viewport(). Do not eagerly send large text in the frame if it would exceed the message cap. Other calls continue to see filtered info only. Deny workspace methods under agent or event invocation, on malformed messages or during teardown.

## Events

The VM advertises subscribed names in the existing catalog. Support `editor:ready`, `buffer:changed`, `file:saved`, `file:reloaded`, `file:opened`, `cursor:moved`, `mode:changed`, `window:buffer_changed`, `window:focused`, `window:layout_changed`, `window:closed`, `editor:resize`. Queue a ready event for a newly active subscriber. Keep payloads as in reference/src/editor.rs:7744–7825 and 23929–23946 where supported. Buffer change has buffer_id (index), buffer_name, file_path, revision, line_count, cursor {line,column}. Cursor has x, y, lsp_character (UTF-16), mode, buffer_index, window_id, cause and from/to. Mode has from, to, old_mode, new_mode, cause. Window switch includes buffer_index and window_id. Preserve immutable operation-time data, registration and delivery order, input responsiveness and explicit bounded queues. Do not include file text or serialized viewport rows in event payloads. Command results use the existing notices; callbacks with no output need no extra status.
