# Frame protocol adapter

Run `env -u NO_COLOR python3 -B phase6/check.py` from the root. [The screen driver](driver.k1) translates the [frame protocol](../../../phase6/contract.md) to typed editor events. It serializes the resulting grid and flushes each complete frame before reading the next event.

[The Python preview](../../../phase6/show.py) connects terminal keys and ANSI output to this driver. Neither transport owns the editing state. [The editor](../../../src/editor.k1) updates that state, including viewport placement, even if the host skips the next paint. [Rendering](../../../src/ui/render.k1) reads a prepared display and writes to a caller-owned frame arena.

[Try the preview](../../../phase6/README.md) or [read the source map](../../../src/README.md). The current scope covers one in-memory document, one optional Vim split, one Helix selection and plain text with Red's bundled dark palette.
