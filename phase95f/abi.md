# Local provider and editor interface

## Launch and commands

- `--agent-provider /absolute/executable` opts into a trusted local executable. Start lazily on a prompt. A provider runs in its own group with minimal environment, root directory / and no arguments. The coordinator supplies `red_provider_start(path: *u8): ptr` in services.c. Use existing child-send/read/quiet/stop. No automatic launch or network traffic. Never send a root, filename, transcript, selection or buffer unless the user approved the corresponding tool call.
- Optional `--agent-read doc.md` permits asking to read **one exact relative file**. `--agent-write doc.md` also permits asking to replace or edit that same file. Require the matching read flag first or validate after parsing. Reject repeats, absolute paths, traversal, links, private state, sensitive/hidden paths, outside-root and mismatched paths. Use a narrow direct child filename if necessary. Require a real, already open, active file under the resolved root. No creation. Reject agent flags without a provider.
- `:ask TEXT` starts a turn. Support `:ask` with a composer if practical. One active turn. Reject concurrent submissions as busy. Keep the process and session for sequential prompts. Stream visible text as `Agent: TEXT` and retain the final message for `:agent-last`. `:agent-stop` or Escape in normal mode cancels the active turn, closes the old connection and yields `Agent cancelled`. `:agent-reset` retires the session, clears text and allows a new session. `:agent-revoke` retires it and disables provider access for the rest of the process. Do not interfere with existing `:agent OWNER/COMMAND`, search, modal, dirty quit, or typing. Never print uncontrolled terminal bytes.
- `--grant-agent OWNER/COMMAND` is a distinct repeatable permission to control the provider from specific ordinary Lua commands, requiring both the plugin worker and provider. Bind the initiating generation. The new nested Lua methods are `AgentSubmit {"text":"...","transcript":""}`, `AgentPrompt {"session_id":"1","text":"..."}`, `AgentStop {}`, `AgentCancel {"session_id":"1"}`, `AgentReset {"start":false}` and `AgentCloseSession {"session_id":"1"}`. Support reset false. Use current response envelope with value null on success, errors for disabled, wrong session, missing grant, wrong owner or busy. Keep transcript local. Target notifications only to the initiating live generation that subscribed. No cross-owner delivery. A guest cannot stop a user-owned turn. Tear down plugin-owned sessions on successful replacement or unload. No provider requests from agent invocations, listeners or lifecycle hooks.
- Use Red's `agent:session_created` (session_id), `agent:turn_started` (session_id, turn_id), `agent:update` (session_id, text), `agent:message_completed` (session_id, text), `agent:completed` (session_id, stop_reason completed or interrupted), `agent:cancelled` (session_id), and `agent:error` (session_id, message) with string IDs. Only explicitly authorized initiating plugins receive events. Direct terminal commands do not broadcast provider output to plugins.

## Framing

One UTF-8 JSON object per Content-Length frame. Use numeric positive session and turn IDs minted by K1, never reused in the process. The first prompt to each provider carries an entirely new session ID. The host sends only these shapes.

```json
{"op":"prompt","session":1,"turn":1,"text":"hello"}
{"op":"result","session":1,"turn":1,"call":1,"ok":true,"value":{}}
{"op":"result","session":1,"turn":1,"call":1,"ok":false,"error":"denied"}
{"op":"cancel","session":1,"turn":1}
```

Send cancel best-effort on stop and release the child. A fresh prompt after failure or cancellation reconnects with a new session. A process sends an accepted message before deltas or tools, exactly one terminal message, and waits for each tool result before sending anything else.

```json
{"op":"accepted","session":1,"turn":1}
{"op":"delta","session":1,"turn":1,"text":"Hello"}
{"op":"tool","session":1,"turn":1,"call":1,"tool":"read_file","arguments":{"path":"doc.md","start_line":1,"line_count":400}}
{"op":"completed","session":1,"turn":1}
{"op":"error","session":1,"turn":1,"message":"offline"}
```

Match both IDs and require consecutive 1-based calls per turn. Fail closed on wrong IDs, unknown or duplicate fields, invalid state transitions, malformed or oversized input, unsolicited bytes while awaiting approval, expired deadlines or EOF. Close the bad worker, dismiss its prompt and keep the editor usable. Use `Agent failed` as a recognizable failure prefix. A rejected tool returns a correlated error and can be followed by completion. Bound the turn to 32 tool calls, 512 KiB per incoming frame, 64 KiB reply text and a 30 second execution budget excluding human decisions. Keep input responsive and retain only the last answer for display. Do not mix confirmation with a user command or an ordinary plugin dialog.

## File tools

- Match the active path and originating buffer, generation and revision again before every answer. A later edit, reload or switch away and back invalidates the previous read. No implicit focus switch. Use `denied` for invalid authority, `declined` for refusal, `stale` for an obsolete revision, `dirty` for an unsafe unsaved write, `conflict` for changed backing bytes, `invalid` for malformed, unsupported or ambiguous edits, `limit` for oversize reads or writes. A refusal must never be silently retried. Bind prior approval to the same turn and exact file. No implicit agent tool access through other plugin grants.
- For a permitted read ask with title `Read doc.md?` in the existing K1 dialog style. Cancel is the default. Enter, n or Escape declines, y accepts. Use an exclusive, host-owned prompt with revalidation, clean teardown and no paste submission. Support 1-based start_line and line_count, default 1 and 400, max 1,000 lines and 256 KiB of text, optional expected_revision. Use Rust agent_file_page and result shape in editor.rs including content, revision, exists, start_line, end_line, truncated, line_truncated and next_line. Read live text even when dirty.
- `write_file` takes path, expected_revision, content. `apply_edits` takes path, expected_revision, edits of {start:{line,character},end:{line,character},new_text}. Use Red's zero-based UTF-16 positions. Validate the entire strict batch, 1 to 128, rejecting invalid coordinates, splits within surrogate pairs, ambiguity, NULs and oversized buffers. Require the current turn's successful read and exact revision. Refuse dirty writes. Show what would be saved and ask with title `Save doc.md?` default Cancel. Include a bounded, clear preview of the change. Never apply to a changed or hidden target. Decline leaves bytes and history untouched.
- Reuse the editor's transaction, change notification and checked save paths. One approved change is a single attributed undo step. A generation of zero on the existing copied history origin is available to reserve for agent edits. Show session and turn IDs in the history projection. Protect old history pins. Successful write reply needs ok, applied, saved, changed, created, path (root-relative) and revision. Report unchanged inputs truthfully. Return errors without implicit saves. On backing-store changes detected before approval do not mutate the document. A failure during actual save must never clobber external disk contents.
- Use existing read-only Lua tool dispatch for manual `:agent` as before. This batch does not grant providers arbitrary plugin, workspace or shell access. No live credentials or user projects in automated tests.
