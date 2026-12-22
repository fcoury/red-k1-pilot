# Porting

Follow [the Red porting rules](../../MIGRATION.md#idiomatic-k1-for-red). Use the guest only for script execution and type conversion. K1 owns request identity, grants, snapshots and document state. Requests are valid only for their originating generation and command. Decode an entire batch before touching history. Use Unicode scalar positions for plugin documents, UTF-16 positions for LSP and graphemes for display. Save and undo use the same editor paths as normal input.
