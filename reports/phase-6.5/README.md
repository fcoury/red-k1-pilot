# Phase 6.5 · Editor architecture

**Proceed to Phase 7.** The K1 core now owns editing and window state independently of painting. Both keyboard differences recorded in Phase 6 are fixed. The preview still edits a single in-memory buffer. Opening, saving, native terminal handling and multiple buffers remain Phase 7 work.

## Read or try it

Start at [the editor type](../../src/editor.k1#L31), follow [one event](../../src/app.k1#L53), then inspect [the renderer](../../src/ui/render.k1#L101). The [source map](../../src/README.md) explains who owns each allocation and when views expire. Use the [migration guide](../../migration/README.md) to rebuild both test adapters.

```fish
env -u NO_COLOR python3 -B phase6/show.py
env -u NO_COLOR python3 -B phase6/show.py --helix
```

Press `i` to type, Escape to leave Insert mode and Ctrl-Q to discard the practice document. In Vim, press Ctrl-W then `v` to split. Ctrl-W then `w` changes focus.

## Architecture

| Responsibility | Before | Now |
| --- | --- | --- |
| Editor coordination | The screen held a keyboard editor and dispatched layout commands. | [Editor](../../src/editor.k1) owns a file buffer, window manager, config, modes, registers and repeat state. |
| Host boundary | Keyboard and screen drivers used different dispatch paths. | Both decode into [typed events](../../src/app.k1). Updating returns the prepared display. The host decides when to draw. |
| Text and history | The keyboard indexed the document and owned a history session. | [File buffer](../../src/buffer.k1) owns its label, session, grapheme index and selection history. All changes pass through the existing session. |
| Split views | The inactive cursor and top line borrowed history mark slots. | [Each view](../../src/window.k1) holds a buffer ID, cursor, preferred column and scroll state. Ordered scalar edits update the sibling. User marks remain available. |
| Rendering | Drawing could adjust scroll state. | Layout completes during update. The UI reads a display value, borrowing the text index until the next mutation. Drawing twice or skipping a paint preserves state. |
| Protocols | Production operations and binary entry points lived together. | [Test adapters](../../migration/drivers/) own framing, validation, timing and I/O. The Python preview still connects the screen adapter to the terminal. |

The [boundary checks](../../migration/phase65/boundaries.py) guard against terminal dependencies, a second mutation path and direct UI access to the editor. [Runtime tests](../../src/ui/tests.k1#L266) cover repeated and skipped renders, copied host input, independent split positions and preservation of marks. K1 compiles `src/` as a source dependency. Use `k1 check src`, `k1 test src` and the adapter build commands. A direct `k1 build src` requests a native library export, which this source module does not provide.

## Corrections and review

- **Vim.** On `a\rb\r`, `jl` now reports `2:2` and still paints the cursor on the last visible cell. Direct deletion, operator ranges and history restoration handle interior CR, final CR, LF and CRLF separately.
- **Helix.** On `e\u0301👋`, `wd` selects and deletes both graphemes, and undo restores them. Word movement compares the relevant scalar classes at grapheme boundaries. A [generated table](../../src/editor/categories.k1) replaces broad symbol ranges. The [reproducibility check](../../migration/phase65/check_categories.py) regenerates the table from the locked compiler and regex data. This introduces no extra runtime library.
- **Review.** Two independent readers inspected `7188eb1`, then reproduced each other's findings. The [review record](review-differences.json) shows failures before their respective repairs. The test set grew between rounds. One fixer handled all three rounds. The first corrected symbol classification, CR edits, cursor restoration and short splits. The second fixed `d$` and `dw` across an interior CR and word navigation in a short split. The third cleared old command warnings on split and focus while preserving them on resize.
- Both readers reran their examples on `b61b067`. No reported case was refuted or left unresolved within scope. Initial probes included inherited behavior and one newly introduced symbol-class regression involving `❶`. The final tests exercise both directions of that distinction.

## Verification

| Set | Keyboard runs | Screen runs |
| --- | ---: | ---: |
| Original public | 95 | 47 |
| Earlier review suites | 627 | 112 |
| Previously reserved, now regression checks | 54 | 36 |
| Phase 6.5 corrections | 12 | 12 |
| Phase 6.5 review cases | 81 | 119 |
| Fresh reserved cases | 48 | 48 |
| **Total per K1 build** | **917** | **374** |

- [Keyboard](verified-5.json) matched 6,424 states across 5,507 keys. [Screen](verified-6.json) matched 2,542 frames covering 4,268,468 cells. Counts include overlapping inputs across suites. Both Rust profiles and the four K1 profiles agreed. No failed or skipped cases. All builds rejected 14 malformed keyboard and 19 malformed screen streams.
- The [core and keyboard tests](k1-5-release.log) and [screen tests](k1-6-release.log) passed in debug, optimized and sanitizer builds. The core ran 6 static and 44 native tests. Each adapter added one static and one native test. Static tests also run in the native suite. Independent Clang AddressSanitizer builds instrumented 215 keyboard and 232 screen functions. Precompiled runtime and Unicode code are outside that coverage.
- [Earlier checks](previous.json) passed again, including four runs of the original 30-case baseline, the integrated paste checks, 675 text cases, 7,986 storage steps and 6,464 history steps. Paste, text, storage and history also passed their operational checks. The 25 underlying K1 inputs to the earlier suites matched their historical hashes.
- [Seven Rust save journeys](terminal-5.json) produced the same bytes as the K1 model. [Both live terminal programs](terminal-6.json) matched at 26 visible states each. [Twelve additional PTY sessions](../../tests/preview.py) matched 53 flushes and restored the terminal. [The stream test](limit.json) checked the 4,096-event boundary. [macOS leaks](heap.log) reported zero leaked bytes in 128 public sessions covering 812 frames.

## Timing

| Path | K1 p95 | Limit |
| --- | ---: | ---: |
| [Insertion](measurement-5.json) | 16.166 µs | 1 ms |
| [Horizontal motion](measurement-5.json) | 0.166 µs | 1 ms |
| [Vertical motion through the grid](measurement-6.json) | 4.291 µs | 16 ms |
| [Keypress to terminal flush](measurement-6.json) | 1.970 ms | 16 ms |

The terminal run took 5.320 seconds at 60 Hz. All 321 flushes matched. Measurements retain warmups and exclude the first 20 motions from the reported p95. The terminal number includes the Python host and excludes physical display latency. Host load varied. These runs establish the budget for the specified small workloads only.

## Reproduction and limits

[The contract](../../migration/phase65/contract.md) began at Phase 6 on `fe07801`. The reference was Rust Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. New reference checks were frozen at `c190658` after two Rust repetitions per profile. The scored source was `b61b067f089e5ad0d8bc4db65984c10756062c7b`. See the verification records for hashes. The six compatibility links in `candidate/storage/` retain the paths checked by Phase 4. The original worktree and earlier milestones stayed unchanged.

The generator code was visible to the translator. The coordinator kept the random seeds, instantiated reserved cases and scoring results outside worker contexts. This was a shared account, so isolation was procedural. The local trial used one coordinator, one translator and two readers on Apple Silicon macOS with K1 v2026.12.02 and Rust 1.99.1. From 20:42:42 to 20:59:26 UTC on December 21, 2026, elapsed time through measurement was 16 minutes 44 seconds. No hosted fleet ran. Human time and model cost were unavailable.

The preview retains a bounded command set, a fixed theme, one optional Vim split, a single Helix selection and the existing Unicode bridge. The editor rebuilds its grapheme index on edits. Multiple disjoint changes inside one replacement may require a richer anchor diff. Keep using Rust Red for real files.
