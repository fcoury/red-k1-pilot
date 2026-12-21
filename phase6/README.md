# Phase 6 · Terminal preview

Run this from the pilot root in a color terminal at least 48 columns by 10 rows. The default view opens a practice document with key hints. All edits stay in memory. **Ctrl-Q exits and discards them.**

```fish
env -u NO_COLOR python3 -B phase6/show.py
env -u NO_COLOR python3 -B phase6/show.py --helix
env -u NO_COLOR python3 -B phase6/show.py --wrap --text 'Try editing this line'
```

| Try | Keys |
| --- | --- |
| Move in Normal mode | `h` `j` `k` `l` or arrow keys |
| Type at the cursor | `i`, type, then Escape |
| Delete two characters in Vim | `2x` |
| Undo and redo in Vim | `u`, then Ctrl-R |
| Split a Vim view | Ctrl-W then `v` or `s` |
| Switch between the two Vim views | Ctrl-W then `w` |
| Select, delete, undo and redo in Helix | `vlduU` |
| Exit without saving | Ctrl-Q or Ctrl-C |

[The K1 screen](../migration/drivers/screen/README.md) owns the grid, layout, styles and scrolling. The [terminal adapter](show.py) reads keys and terminal size, forwards events to one persistent K1 process and writes changed rows as ANSI. It keeps the cursor on the coordinates K1 reports. Wide graphemes paint over reserved cells. The terminal uses its own caret in Vim Insert mode.

This trial supports one plain-text buffer, one optional Vim split, a fixed Red theme and [the Phase 5 command subset](../migration/drivers/keyboard/README.md). It accepts literal text with `--text`. No file is opened or saved. The trial protocol caps a session at 4,096 events, displays up to 240 × 100 cells and pauses below the minimum size. See [the contract](contract.md) for exact limits.

## Build and verify

Use the [pinned toolchain](../README.md#reproduce-on-this-mac) and the [Phase 2 Unicode archives](../phase2/README.md). The comparison requires the pristine Rust checkout at `reference/`. The build reuses Phase 5's disposable Cargo host and target under `.work/`. No changes are required to the installed editor or upstream worktree.

```fish
env -u NO_COLOR python3 -B phase6/build.py
env -u NO_COLOR python3 -B phase6/check.py
env -u NO_COLOR python3 -B phase6/show.py
```

- [The observer](oracle.rs) uses Red's key dispatcher and renderer. It writes complete frames, including every cell's text and colors. [The harness](harness.py) compares all fields except elapsed time.
- [The baseline](baseline.json) locks reference digests, cases and dependencies. [The visible trace](visible.jsonl.gz) stores each frame as JSON with adjacent cells of the same style grouped together.
- [The public checks](check.py) build in fresh directories and also run a Clang AddressSanitizer pass over emitted K1 functions. [The case generator](cases.py) includes movement, editing, wrapping, resizing, splits and selections.
- The first freeze requires a fresh reserved cohort. Leave the frozen files intact. Only the coordinator scores the reviewed source on the machine holding the private seed.

## Coordinator checks

Run these after review, on the same build, with tmux installed. The original release editor from Phase 0 is required for the terminal check.

```fish
env -u NO_COLOR python3 -B phase6/check.py --score
env -u NO_COLOR python3 -B phase6/terminal.py
env -u NO_COLOR python3 -B phase6/measure.py
```

[The terminal comparison](terminal.py) uses isolated tmux servers, temporary homes and a disposable Rust file. It checks the visible output against Red's grid and checks truecolor values. [The timing run](measure.py) compares the grid trace and the preview's output bytes, then measures input to flush over a pseudo-terminal. Preserve the first valid run and its warmup samples.
