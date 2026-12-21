# Phase 6 · Visible editor trial

**Goal.** Render a real, editable in-memory document using the Phase 5 K1 keyboard model. Compare complete terminal grids with pinned Rust Red after every input, then let a person try the same K1 renderer in a terminal.

## Scope

- Red revision `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, Apple Silicon macOS, bundled `red.json`, plain text named `notes.txt`. Use an isolated home, absolute line numbers, tab stops of four, scrolloff three, fixed mode, filename and position sections, no status icons, hints, updates, clipboard, LSP or plugins. See [configuration](harness.py). Keep Red's own powerline separators.
- Drive [the Rust observer](oracle.rs) through real key events and `Editor::render`. Read the complete public `RenderBuffer`, rendered cursor, active bounds, scroll offsets and focus. Real Ctrl-W sequences open a shared-buffer split or switch views. Resize uses Red's layout helper. Each comparison is a full redraw, independent of terminal diff strategies.
- Implement the grid, view state, scrolling, line numbers, active line and cursor styling, selection, separators, status and command rows in standalone K1. Reuse the earlier K1 modules unchanged, including Phase 5 dispatch, history, storage and the existing Unicode bridge. Views have separate cursors and offsets and share one document. One Vim split, horizontal or vertical, is sufficient. Keep text ownership and mutations under the existing session. No runtime fixture access, second editor model, baked frames or Rust renderer calls.
- [The cases](cases.py) define the journeys and generated families. Include Unicode and tabs, edits, counts, undo, command errors, wrapped text, horizontal and vertical scroll, resizing, splitting, focus, and single-selection Helix. Exclude full command composition, arbitrary nested splits, wrapped split navigation, syntax highlighting, plugins, alternate themes, real file I/O, desktop UI and release terminal lifecycle. A small host may adapt keys and draw K1 cells as ANSI in a temporary preview.
- Freeze fixtures, harness, drivers and expected digests before translation. Run both Rust profiles twice. Challenge values, errors, order, omissions, duplicates and ignored timestamps. Keep fresh held-out inputs in coordinator-only storage outside Git. Require every header field except elapsed time, every cell including spaces, every style and every intermediate frame to match. Check all four K1 builds, malformed inputs and source hashes. Two independent readers review a frozen draft and cross-check each other's findings before one fixer repairs it. Preserve review cases separately. No skips, unexplained differences or unresolved material risks.
- **Motion gate.** Use [Red's 16 ms motion budget](https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/docs/performance.md) for this slice. Run 320 vertical motions over a 230-line plain-text Rust example in an 80 × 24 view. Compare all frames. Require optimized K1 p95 below 16 ms for synchronous key dispatch through grid construction, excluding wire I/O. Also require p95 below 16 ms from sending one key until the preview flush arrives in a real local PTY. Pace at 60 Hz for at least five seconds, one key outstanding, retaining all samples. Exclude only the first 20 motions in each run. Use nearest rank. This does not measure a physical display or the full plugin release gate.
- Verify the live preview separately in a color-capable terminal, including visible editing, undo, scrolling, split focus and exit. Four roles, up to three repair rounds, stop after two without progress or eight hours from 20:22:43 UTC on December 21. Local only. The unchanged Rust editor is the rollback. Record the decision, preserve a passing snapshot on main and phase-6.

## Frame protocol

Unpadded little-endian u32 words. Input starts with the scenario count (1–128). Each scenario begins with width (48–240), height (10–100), flags (0–3, bit 0 Helix, bit 1 wrap), UTF-8 byte length (0–65536), then exactly those text bytes. Start a new session. Emit a frame immediately. For each subsequent event word emit and flush a frame before reading another word. End a scenario with zero, without another frame. Maximum 4096 events. Require EOF after the last scenario.

- Normalized keys are Unicode scalar values. Allow Escape 27, Backspace 8, Enter 13 and Ctrl-R 18. Reject other controls, invalid scalars and invalid UTF-8.
- Special events are `0x110000` for vertical split, `0x110001` for horizontal split and `0x110002` for focus next. A resize is `0x200000 | (width << 8) | height`. The preview requests splits in Vim Normal mode only. Ignore unsupported layout commands safely.
- Reject invalid fields, truncation and trailing data with a nonzero exit. Emit no frame for a failed event. Earlier complete frames are allowed. Bound document growth at the Phase 4 limit. Release all view, grid and session storage on reset and failure.

Each output frame has one length word followed by exactly that many bytes (at most 4 MiB). Start with 14 words in order.

| Offsets | Contents |
| --- | --- |
| 0–3 | Width, height, window count, active index (zero-based) |
| 4–7 | Active window x, y, width, height, excluding separators and the two bottom rows |
| 8–11 | Active top buffer line, left display column, rendered cursor x, y (all zero-based) |
| 12–13 | Elapsed nanoseconds low and high words |

Follow with exactly width × height cells in row-major order. Each cell has four words (foreground RGB, background RGB, attribute bits, text byte count) and the raw UTF-8 text. RGB uses `0x00RRGGBB`, with `0xffffffff` for absent. Bit 0 means bold, bit 1 italic and bit 2 underline. Include continuation cells exactly as Red paints them. Do not trim, quantize or pad cell text.

The compressed public trace uses one JSON record per frame. Each row groups adjacent cells of equal style as `[fg, bg, bits, array_of_cell_strings]`. The binary comparison uses the original ungrouped cells.
