# Phase 5 · Keyboard editing

The [agreement](contract.md) bounds this trial to representative Vim and single-selection Helix sequences. The Rust oracle drives the production input path one press at a time. Its [observer](observe.rs) sees register values, cursor positions, text, pending keys and committed history before and after each key. It reads Helix mode, count and selection directly from the Felix session. This matters when the outer editor still reports Normal during a selection.

## Reproduce from the pilot root

Use the [reference checkout and pinned tools](../README.md#reproduce-on-this-mac). The Rust binary needs its own Cargo target, which [build.py](build.py) supplies. For a fresh checkout, first build the Phase 0 reference and [Phase 2 Unicode libraries](../phase2/README.md). Those dependencies are already staged on the pilot Mac.

```fish
env -u NO_COLOR python3 -B phase5/build.py
env -u NO_COLOR python3 -B phase5/check.py
env -u NO_COLOR python3 -B phase5/show.py
env -u NO_COLOR python3 -B phase5/show.py vim-macro-count
env -u NO_COLOR python3 -B phase5/show.py macro-append-0
env -u NO_COLOR python3 -B phase5/show.py helix-selection
env -u NO_COLOR python3 -B phase5/show.py --list
```

For a custom experiment, these commands run only the K1 component. Input is in memory, and the tool prints each key and its resulting state. Use `<Esc>`, `<Enter>`, `<BS>`, `<C-r>` and `<lt>` for special keys and a literal less-than sign. The bounded trial supports a subset of the commands in each editor.

```fish
env -u NO_COLOR python3 -B phase5/show.py --text "abc" --keys "i👋<Esc>0xu<C-r>"
env -u NO_COLOR python3 -B phase5/show.py --helix --text "abcde" --keys "vlduU"
```

- [The Rust driver](oracle.rs) uses a new editor per sequence. It disables plugins, native clipboard access, external language servers, AI and update checks. It never receives precomputed actions.
- [The public scenarios](cases.py) map each Unicode scalar in a key string to one keypress, including Escape, Backspace, Enter and Ctrl-R. The [public trace](visible.jsonl) holds expected initial and post-key observations. The [baseline](baseline.json) pins the generator, comparator, K1 dependencies and reference builds. No private input text is in these files.
- [The comparison](harness.py) preserves all payloads, including register shape, empty values, selection direction, error text and every intermediate state. Only elapsed times are excluded.
- [Review regressions](regressions.py) add 627 public scenarios. Their [separate digest](review.json) covers the input and every state, including repetitions with different starting text. The public check replays both Rust profiles and all four K1 builds against these scenarios. They do not count toward the original 149 scenarios.
- [The terminal check](terminal.py) separately replays selected sequences through a real PTY using the original release binary. It waits for individual event completion and compares each disposable saved file with the K1 result. It never opens an existing user document.
- For a named scenario, [the inspector](show.py) displays a trace only after every state matches the Rust reference. History shows the selected node and total nodes. Zero means the history root. Rev counts document mutations, including those during undo and redo. In `macro-append-0`, the two appends in one playback undo together. That single command moves the revision from 3 to 5.

## Coordinator run

After reviewing and freezing the implementation, run the following commands on the machine with the private cohort.

```fish
env -u NO_COLOR python3 -B phase5/check.py --score
env -u NO_COLOR python3 -B phase5/terminal.py
env -u NO_COLOR python3 -B phase5/measure.py
```

Keep the first valid timing result. `.work/phase5/` holds build products and run logs. Rust renders as part of dispatch. K1 measures its editing state updates. Use these timings to evaluate the K1 budget only. The keyboard component is not a terminal renderer.

The initial reference freeze requires a fresh set of reserved inputs and an independent coordinator. A changed candidate after scoring needs new reserved cases. Do not replace the original baseline in place.
