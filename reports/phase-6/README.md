# Phase 6 · Visible editor

**The rendering trial passed.** The [interactive preview](../../phase6/README.md) runs the K1 keyboard, history, document and screen together. All 83 frozen scenarios and 112 additional rendering cases matched Red. Two extra probes found differences in the pre-existing keyboard model. Resolve them before relying on the port for real documents.

## Try it

From the pilot root, run the following command after the [build steps](../../phase6/README.md#build-and-verify).

```fish
env -u NO_COLOR python3 -B phase6/show.py
```

1. **Edit.** Press `i`, type a few characters and press Escape. The status bar shows `[+]`. Press `u` to undo.
2. **Split.** Press Ctrl-W then `v`. Move with `j` and `k` and edit the right view. Both panes show the same document.
3. **Switch.** Press Ctrl-W then `w`. The first pane has its own cursor and scroll position.
4. **Exit.** Press Ctrl-Q. The practice document stays in memory and the program discards it on exit.

Use `--helix` to try a single directed selection or `--wrap` to wrap long lines. The trial uses the bundled Red dark theme, plain text and a fixed filename. The installed Red editor and user files remain untouched.

## What runs where

```mermaid
flowchart LR
    A[Terminal] -->|Keys and resize| B[Python terminal host]
    B -->|Normalized events| C[K1 screen and views]
    C -->|Editing keys| D[K1 keyboard]
    D --> E[History and document]
    E -->|Grapheme positions| C
    C -->|Styled grid and cursor| B
    B -->|Changed rows in ANSI| A
```

[The views](../../candidate/screen/views.k1) keep separate cursors and scroll offsets over one history session. [The renderer](../../candidate/screen/render.k1) draws text, the gutter, selections and the cursor. [The status row](../../candidate/screen/status.k1) shows the mode, dirty state, position and active window. [The host](../../phase6/show.py) handles terminal input, resizing, changed rows and restoration. K1 still uses the earlier native Unicode bridge.

[The Rust observer](../../phase6/oracle.rs) reads Red's full cell grid after each event, including the initial frame. It records the active view, bounds, offsets, cursor, UTF-8 cell text, foreground and background colors, and bold, italic and underline flags. Only elapsed time is excluded from comparison.

## Verification

| Set | Cases per build | Frames | Cells | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen public | 47 | 367 | 479,623 | 0 | 0 |
| Frozen held-out | 36 | 287 | 403,844 | 0 | 0 |
| Additional rendering checks | 112 | 827 | 1,593,485 | 0 | 0 |
| **Total** | **195** | **1,481** | **2,476,952** | **0** | **0** |

- [Both Rust profiles ran twice](freeze.log) before translation. The [frozen comparator](../../phase6/harness.py) rejected 14 injected failures, including a different error glyph, missing and reordered frames and stale positions. It accepted a duration change.
- [The final run](verified.json) covered Rust debug and release plus K1 debug, optimized, sanitizer and Clang AddressSanitizer builds. All six rejected 19 malformed streams. [Debug](k1-debug.log), [optimized](k1-release.log) and [sanitizer](k1-sanitize.log) each passed 4 static checks and 15 native tests, including those 4. Clang instrumented 220 emitted K1 functions and verified load and store hooks. This excludes precompiled runtime and Unicode code.
- [The terminal checks](terminal.json) matched 26 visible states in each editor across four journeys and verified truecolor values in tmux. The original editor used temporary files. The preview's practice document also matched nine terminal flushes, including arrow keys, Unicode typing and undo. Terminal settings were identical after exit. A preflight check caught macOS retyping pending input on exit. The adapter now discards unread raw input when restoring the terminal.
- [The stream check](stream.py) verified all 4,097 frames through the 4,096-event limit. [Both optimized and ASan builds](limit.json) rejected the next event without writing another frame. [macOS leaks](heap.log) reported zero leaked bytes over 128 sessions and 972 frames of the scored build. This is evidence for that workload only.
- [52 original Rust tests](rust-tests.log) passed. Phase 0 passed four runs of 30 cases. The unchanged Phase 5 binaries passed all 95 public and 627 review cases again.

## Independent review

Two readers inspected draft `839d1ed` independently and reproduced each other's findings. [The expanded suite](../../phase6/regressions.py) exposed [30 differing scenarios](draft-differences.json). One repair round resolved all 30. Both readers rechecked the repaired builds. No screen-specific finding was refuted or left open in the contracted journeys.

- **Editing the other pane.** A whole-line replacement on Enter moved inactive cursors to the end of the line. [Anchor handling](../../candidate/screen/anchors.k1) preserves common prefixes and suffixes, including during undo and redo. A changed line also refreshes its preferred column. Multiple disjoint changes inside one replacement may require a richer diff.
- **Short splits and wrapped rows.** Short views need bounds checks around movement. [Wrap handling](../../candidate/screen/wrap.k1) preserves a source column when width changes and respects the last visible segment of a partly visible line.
- **Helix width.** Joined emoji can occupy more cells in Red's Helix model than in Vim. The renderer retains the original grapheme and reserves the extra cells. These tests cover selected sequences.

### Known keyboard differences

[Separate Phase 5 traces](keyboard-limits.json) reproduce both discrepancies before rendering on the original Phase 5 binaries. The renderer displays the state provided by the keyboard. Neither probe is part of the frozen frame score.

| Starting text and keys | Red | K1 |
| --- | --- | --- |
| Vim `a\rb\r`, then `jl` | Status `2:2` | Status `2:1`, same screen cursor |
| Helix `e\u0301👋`, then `wd` | Deletes both graphemes | Leaves the accented `e` |

## Motion budget

The [first scored run](measurement.json) used 320 vertical motions over 230 plain-text lines in an 80 × 24 viewport. All 321 grids and 321 preview flushes matched. The terminal run lasted 5.321 seconds with one outstanding key at a time. Each p95 uses the 285th sorted sample after retaining and excluding 20 warmups.

| Stage | Median | p95 | Required p95 |
| --- | ---: | ---: | ---: |
| K1 dispatch through grid construction | 0.00325 ms | 0.003458 ms | < 16 ms |
| Keypress through preview PTY flush | 0.848 ms | 1.138 ms | < 16 ms |

The Rust observer's p95 was 0.318 ms. Its event handler can render before the observer requests a fresh grid. The PTY result includes transport and Python drawing. Physical display latency, plugins and syntax highlighting remain unmeasured.

## Decision and run record

**Proceed to Phase 7 planning.** Prioritize the two keyboard corrections before enabling writes to user files. Phase 7 covers the standalone CLI, terminal lifecycle, configuration, opening, saving and reopening files and safe failure paths. The unchanged Rust editor remains the rollback.

- The [contract](../../phase6/contract.md) pins Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. The [baseline](../../phase6/baseline.json) was committed at `ee3db56`. SHA-256 is `82510aedcffda65f92dc287bd9847f31aa35235d75e6f9106e2387df716d4905`. The scored source is `b55015463ece743ab7ba43c4ee963334a547a12a`. [Verification records](verified.json) contain the compiler, library, source and executable hashes.
- Apple Silicon macOS, Rust 1.99.1, K1 v2026.12.02 and Python 3.13.16. The run through scored measurement took 12 minutes, from 20:22:43 to 20:34:43 UTC on December 21, 2026. One coordinator, one translator and two independent reviewers worked locally. No hosted fleet ran. Human time and model cost were unavailable. The seed stayed outside Git and worker contexts. The shared OS account limits isolation.
