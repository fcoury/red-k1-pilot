# Keyboard protocol adapter

Run `env -u NO_COLOR python3 -B phase5/check.py` from the root. [The driver](driver.k1) owns input validation, timing and writing the [Phase 5 state records](../../../phase5/contract.md). It uses the same [editor](../../../src/editor.k1) and [event entry point](../../../src/app.k1) as the [screen adapter](../screen/README.md). The keyboard harness deliberately skips painting.

- [Vim](../../../src/editor/vim.k1) and [Helix](../../../src/editor/helix.k1) interpret keys. [Motions](../../../src/editor/motions.k1) operate on grapheme positions.
- [The buffer](../../../src/buffer.k1) owns the document, edit history, current text index and selection snapshots. [Playback](../../../src/editor/playback.k1) preserves replacement boundaries within a single macro undo node.
- [The window manager](../../../src/window.k1) retains the per-view cursor and scroll state. The status column counts graphemes. The grid uses display cells.

Use [the Phase 5 inspector](../../../phase5/README.md) for a per-key trace. The command subset, bounded replay and single Helix selection remain in effect.
