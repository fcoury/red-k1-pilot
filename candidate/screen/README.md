# Phase 6 screen

The [frame protocol](../../phase6/contract.md) drives an in-memory editor. This executable reads normalized events and writes complete styled grids. The terminal preview owns key decoding, terminal settings and ANSI output.

## Build and test

From `candidate/screen`, use K1 v2026.12.02 on the little-endian Apple Silicon host. The existing Unicode bridge must be staged at `../text/libs/libredunicode.a`.

```fish
env -u NO_COLOR k1 test . --debug
env -u NO_COLOR k1 build . --debug
env -u NO_COLOR k1 test . --optimize
env -u NO_COLOR k1 build . --optimize
```

Both builds write `.k1-out/screen`. The coordinator runs the comparison and preview separately.

## Ownership and rendering

- [views.k1](views.k1) owns the pane geometry, scroll offsets and focus. One [keyboard editor](../keyboard/editor.k1) owns the document, cursor, selection, registers and history. Every text key goes through its dispatcher.
- The active pane uses the keyboard cursor. Right-biased history marks 0 and 1 store the cursor for each view while inactive. Mark 2 follows the inactive view's top line. Switching focus stores the outgoing cursor and loads the incoming cursor, clamped to the current revision. Enter replaces the whole logical line in the keyboard module, so a position before the cut keeps its original scalar offset.
- [wrap.k1](wrap.k1) measures rows from the existing grapheme index. A run uses absolute grapheme indexes and source display columns. Vim retains source tab stops across a wrap. Helix measures screen tabs again after a wrap. Each view tracks skipped screen rows separately from its first logical line.
- [render.k1](render.k1) paints the gutter, text, selection, bracket pair and cursor. [grid.k1](grid.k1) stores the fixed theme's resolved RGB values. [status.k1](status.k1) draws the configured sections and command row. The status column is one-based in graphemes. The header cursor is zero-based in terminal cells.
- [driver.k1](driver.k1) keeps input bytes through session initialization and releases them on scenario exit. The frame arena owns grid storage, labels and the wire packet. Glyphs borrow the keyboard revision until its next edit or replay. The driver writes the entire frame synchronously before resetting the frame arena and reading another key. Deferred cleanup releases the session and arena on failure as well as normal exit.

## Limits

- The contract uses a fixed theme and filename, one Vim split, one Helix selection and plain text. Nested splits and layout events during insertion, a pending command or Helix editing leave the layout unchanged. Wrapped split navigation and language-aware bracket matching are outside this slice.
- The Phase 5 keyboard determines which commands and motions work. For example, it reports an invalid operator motion for `diw`. A separate bare-CR probe using `a\rb\r` followed by Vim `jl` showed the same screen cursor but a different status position. Rust reported `2:2` and the keyboard reported `2:1`. The public CRLF case matched. The renderer reports the keyboard position directly.
