# Nested requests on the existing plugin channel

The Phase 9 envelope and framing stay in use. Only a normal Lua command can request a document. The K1 CLI accepts a repeated `--grant-documents OWNER/COMMAND` option in the same explicit form as `--grant`. These are separate permissions. Binding an agent grant must never enable document access. Reuse the existing worker flag, validation, owner limits and source checks. Agent tools and event callbacks cannot mutate or inspect documents through this API.

While waiting on a command, the worker can issue synchronous subrequests on its own pipe. The K1 editor must remain asynchronous. Each request uses the active command's id, a strictly increasing call number starting at 1 and one method. The editor sends an answer without incrementing the command id or resetting its three-second deadline. The worker then resumes the same handler. Accept at most 32 subrequests per invocation. The last frame is an ordinary effects or error response.

```json
{"id":2,"call":1,"method":"DocumentSnapshot","params":{}}
{"id":2,"call":1,"response":{"ok":true,"document":{"buffer_index":0,"path":"/tmp/doc.md","revision":0,"text":"a👋b"}}}
{"id":2,"call":2,"method":"DocumentApply","params":{"expected_revision":0,"label":"Mark","edits":[{"range":{"start":{"line":0,"character":1},"end":{"line":0,"character":2}},"expected_text":"👋","text":"雪"}]}}
{"id":2,"call":2,"response":{"ok":true,"transaction_id":"opaque","revision":1}}
{"id":2,"call":3,"method":"DocumentUndo","params":{"transaction_id":"opaque"}}
{"id":2,"call":3,"response":{"ok":true,"revision":2}}
{"id":2,"effects":[["Print","done"]]}
```

The params object may contain a path. Match the current file's absolute name or equivalent resolved path, reject any other path. An unnamed document uses JSON null. Text includes all unsaved edits. K1 validates every request and the actual grant against the originating command. Never trust a worker-supplied owner. Capture document identity and revision at invocation and advance that bound revision only after a successful mutation by this command. Invalidate after buffer replacement, switching, generation changes, intervening edits or unsafe input modes. Reject calls after shutdown begins. Preserve queued callback ordering. Avoid keeping pointers into growing lists across mutations.

A handled failure uses `{"id":2,"call":2,"response":{"ok":false,"error":"document edit range is out of bounds"}}`. Use the errors in Red's editor.rs and the public examples. Use `Document access denied` for missing authority and `Document changed` for a superseded invocation. No document text in errors. Treat malformed envelopes and wrong request identity as protocol failures. For a successful apply or undo with no printed effects, display `Document updated`. Explicit messages and warnings take precedence.

Lua sees a success object or nil and an error object with message, code and result. The coordinator implements the VM binding. K1 owns all policy and edits. Track origin against the existing history, preserve one undo step and invalidate old IDs after reload. The host must not rebind a previously valid ID to a new document or user edit. Keep input limits bounded and document them.
