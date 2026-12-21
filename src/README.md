# Red editor core

Start at [editor.k1](editor.k1#L31). This type owns the current file buffer, window manager, configuration, mode and keyboard state. K1 collects companion methods in the same module, so the methods in [editor/vim.k1](editor/vim.k1) and [editor/helix.k1](editor/helix.k1) both operate on this editor.

## Follow a keypress

1. [app.k1](app.k1#L53) receives a typed key, layout change or resize. The host validates its input before calling `editor.update`.
2. [editor.k1](editor.k1) dispatches editing keys to Vim or Helix. [Motions](editor/motions.k1) use [grapheme positions](editor/positions.k1).
3. [buffer.k1](buffer.k1#L64) converts a replacement to scalar offsets. [The history session](history/session.k1) applies the edit to [document storage](storage/document.k1) and records what undo needs.
4. [window.k1](window.k1) follows changed ranges in the other pane and prepares scroll positions. [wrap.k1](wrap.k1) handles display rows. Each view stores a buffer ID, cursor, column goal and scroll offsets. A split shares the buffer and undo tree.
5. [app.k1](app.k1#L14) returns a display value. The host may skip painting or call [render](ui/render.k1#L101) repeatedly. The resulting [grid](ui/grid.k1) includes the [status row](ui/status.k1).
6. The [preview adapter](../migration/drivers/screen/driver.k1) writes the frame. The [keyboard adapter](../migration/drivers/keyboard/driver.k1) consumes the same event API and reports the state without rendering.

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

## Lifetimes

- The host owns terminal I/O, event decoding and output. Construction copies the UTF-8 document and label. Release the editor once after the last event.
- The buffer owns the grapheme index and the session owns document versions and history. Edits and replay invalidate views into the old index. The active cursor lives in the focused view. History keeps before and after positions for replay.
- A display copies view geometry and borrows the label and text index. Finish using it before the next mutation or editor release. Grid storage and formatted labels expire when the frame arena resets. Glyphs can borrow the text index and expire earlier.
- `editor/` and `ui/` contribute files to the parent module. [The build manifest](build.k1) imports `history/`, `storage/`, `text/` and `paste/` as separate modules. The Unicode archive still supplies segmentation, width and line-break data.

## Build and test

Use the pinned K1 compiler from the pilot root. After [building the Unicode bridge](../phase2/README.md), stage its archive for direct local K1 commands.

```fish
mkdir -p src/text/libs
cp .work/phase2/debug/libs/libredunicode.a src/text/libs/
env -u NO_COLOR k1 check src
env -u NO_COLOR k1 test src --debug
env -u NO_COLOR k1 test src --optimize
env -u NO_COLOR k1 build migration/drivers/screen --debug
```

K1 compiles this source library through its consumers. It has no standalone entry point or native exports. Use [the preview instructions](../phase6/README.md) to build in isolation and run the interactive host. The current editor handles one document and up to two views. Phase 7 will add native terminal and file operations.
