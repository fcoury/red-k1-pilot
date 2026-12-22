# Porting

**Batch B.** Keep stable buffer IDs distinct from zero-based document indices and positions in the recency list. Treat a captured view as invocation-time data and a live query as a request to the current owner. The editor validates both the grant and the originating generation. A switch performed by that exact command can advance its own binding. An intervening user switch invalidates it.

Preserve callback suspension points. A blocking query takes its answer before queued callbacks run and resumes after them. Keep numeric request IDs with callbacks. Treat buffer metadata columns as UTF-8 bytes, cursor positions as grapheme indices, display columns as cells and LSP columns as UTF-16 units.

Follow [the Red porting rules](../../MIGRATION.md#idiomatic-k1-for-red). Use the guest only for script execution and type conversion. K1 owns request identity, grants, snapshots and document state. Requests are valid only for their originating generation and command. Decode an entire batch before touching history. Use Unicode scalar positions for plugin documents, UTF-16 positions for LSP and graphemes for display. Save and undo use the same editor paths as normal input.

**December 22 review.** Validate all preimages against the submitted revision. A right-hand replacement can form a CRLF and change the effective end of a left-hand range. Resolve the effective range before testing unchanged bytes or calculating the resulting length. Use lexical normalization only to identify an already open document. Never use that match to authorize a filesystem operation.
