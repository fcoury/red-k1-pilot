# Phase 5 · Vim and Helix keyboard editing

**Proceed to a bounded Phase 6 rendering trial.** The standalone K1 editor matched Red at every measured step in the [keyboard contract](../../phase5/contract.md). One undo removed a 256-key insertion, 240 horizontal motions left history unchanged, and both editing latency checks passed. The installed Rust editor remains the working editor.

## Try it

Follow the [build instructions](../../phase5/README.md) once. Run the examples from the pilot root. Named examples compare the entire sequence with Red before displaying the trace. Custom keys run in memory on K1 alone.

```fish
env -u NO_COLOR python3 -B phase5/show.py
env -u NO_COLOR python3 -B phase5/show.py macro-append-0
env -u NO_COLOR python3 -B phase5/show.py helix-selection
env -u NO_COLOR python3 -B phase5/show.py --text abc --keys 'iHi<Esc>0xu<C-r>'
```

- [Vim editing](vim-journey.txt) inserts `a👋漢` before `end`. After Escape, `02x` deletes the first two graphemes. The unnamed register contains `a👋`. Undo restores both characters, and Ctrl-R removes them again.
- [Macro playback](macro-append-0.txt) records an append in register `a`. The command `2@a` appends twice. One undo takes `abc!!!` back to `abc!`. The revision advances from 3 to 5 because undo applies two replacements inside that one history node.
- [Helix selection](helix-selection.txt) extends the first selection over `ab` and deletes it. Undo restores both the text and the directed selection. Redo reapplies the deletion.

## What K1 owns

```mermaid
flowchart TD
    K[Normalized key press] --> E[Keyboard dispatcher]
    E --> V[Vim commands, counts, registers and repeat]
    E --> H[Helix mode and directed selection]
    V --> S[History session]
    H --> S
    S --> B[Document edits, dirty state and revisions]
    B --> P[Grapheme and line positions]
    P --> E
```

[The dispatcher](../../candidate/keyboard/editor.k1) routes events to [Vim](../../candidate/keyboard/vim.k1) or [Helix](../../candidate/keyboard/helix.k1). Both use the [Phase 4 session](../../candidate/history/session.k1) to apply, undo and redo changes on the [Phase 3 buffer](../../candidate/storage/document.k1). [Positions](../../candidate/keyboard/positions.k1) reuse Phase 2 graphemes. A successful mutation or replay invalidates the position views. Registers own their bytes across those operations.

The [Rust driver](../../phase5/oracle.rs) sends key events through Red's `test_execute_event` and production event dispatcher. A [read-only observer](../../phase5/observe.rs) in a separate build reads the Helix session directly. The outer editor can still say Normal while Helix is in Select. Only the Rust side uses Vimlet and Felix.

## Verification

| Set | Trials per build | Key presses | Initial and post-key states | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: | ---: |
| Frozen public | 95 | 583 | 678 | 0 | 0 |
| Frozen held-out | 54 | 339 | 393 | 0 | 0 |
| Additional review cases | 627 | 3,888 | 4,515 | 0 | 0 |

- **All six builds agreed.** Rust debug and release and K1 debug, optimized, sanitizer and Clang AddressSanitizer each ran the three sets. Each rejected 14 malformed streams. [The results](verified.json) include per-build counts and source, compiler, library and binary hashes.
- **The frozen set covers 108 Vim and 41 Helix trials.** The [reference runs](freeze.log) agreed twice per Rust profile before translation. The [baseline](../../phase5/baseline.json) pins observations and the original comparator. The comparator caught 14 injected faults and accepted a timing-only change. It compares mode, pending input, cursor, bytes, dirty state, revision, history, registers, selection and errors after each key.
- **The [review cases](../../phase5/regressions.py) have a [separate digest](../../phase5/review.json).** One trial repeats the public empty-line example. Across both sets there were 776 runs with 775 distinct inputs per build. The extra cases remain separate from the held-out score.
- **The [terminal check](terminal.json) passed all seven journeys.** The original release editor received input in an 80 × 24 pseudo-terminal and saved temporary files. Their bytes matched the final K1 states. This covers real Rust terminal input and saves. K1 still has no terminal frontend or file writer.
- **Local tests passed.** The [debug](k1-debug.log), [optimized](k1-release.log) and [sanitizer](k1-sanitize.log) profiles each passed 3 static checks and 16 native tests, including the same 3 checks. The independent Clang pass marked 182 emitted functions and verified load and store hooks. The precompiled K1 runtime and native Unicode archive fall outside that instrumentation. The [macOS leak check](heap.log) found zero leaked bytes on the scored release binary across 722 public and review sessions.
- **Earlier checks stayed green.** [Twelve Red editing tests](vim-tests.log) and [four Felix tests](felix-tests.log) passed. The Phase 0 suite passed four runs of 30 cases. The Phase 4 public suite passed 3,377 steps, plus a 3,840-step ownership stress run. Prior K1 modules and their frozen contracts stayed unchanged.

## Review and repair

Two independent readers reviewed draft `a05b21e`, submitted findings separately, then reproduced each other's examples. The coordinator reproduced [68 differing scenarios](draft-differences.json) across all four draft builds in the expanded 627-case suite. The original public suite had passed. These differences showed why the review needed new starting documents as well as new commands.

| Confirmed finding | Repair |
| --- | --- |
| Counted macro appends merged into a single replacement and changed replay revisions. | [Playback](../../candidate/keyboard/playback.k1) transfers each completed action's edit images into a group, then returns them in order to the pending transaction for one commit. |
| Dot replay skipped a grapheme after a combining mark and could raise a false error at the end of a document. | Use the replay edit's endpoint and distinguish pending operator errors from a repeat without a target. |
| CRLF motion, blank-line changes, counted words, Unicode spaces and linewise puts chose the wrong range or column. | [Motion handling](../../candidate/keyboard/motions.k1) separates horizontal cursor limits from edit boundaries and preserves linewise register shape. |
| Enter copied literal tabs into the new indentation. | Compute the display width at four-cell tab stops and insert that many spaces. |
| Helix word selection started or ended on the wrong side of whitespace, CRLF or a combining mark. | Preserve directed grapheme boundaries and translate them to scalar offsets for comparison. |

Both readers rechecked `0337175` after one repair round. The behavior reader's 531 varied-document cases and 20 focused examples passed. The ownership reader verified 96 distinct examples on all six builds. These probes overlap the review set. No findings were refuted or left unresolved within scope.

During validation macOS rejected a binary overwritten while a previous process still held it open. The crash report identified an invalid code signature. [The build](../../phase5/check.py) now moves each new executable into place atomically. The timed-out leak probe was repeated using regular files for I/O. All subsequent checks passed.

## Performance

The [first scored run](measurement.json) used a 512-byte line followed by LF. Timing covers dispatch and synchronous editing work. The first 20 inserts and 20 motions were retained and excluded from the corresponding nearest-rank p95. The original Red call includes rendering, so its times provide context only.

| Operation | Observations after warmup | K1 p95 | Budget | Rust p95 |
| --- | ---: | ---: | ---: | ---: |
| Insert | 236 | 20 µs | < 1 ms | 304.042 µs |
| Horizontal movement | 220 | 0.041 µs | < 1 ms | 357.542 µs |

**Movement reached the timer's resolution.** Of 220 samples, 89 recorded zero and 127 recorded 41 ns. A [separate wall-clock check](motion.py) timed the entire optimized process, including launch and output, for 4,096 horizontal motions. [All 4,097 states matched Red](motion.json). The entire call took 18.983 ms. At least 205 presses took at least the p95 time, so dividing the total by 205 bounds this second run's p95 at 92.601 µs. Neither measurement estimates interactive screen latency.

## Limits and next decision

- This trial covers selected commands, one document and a single Helix selection. Word classes use selected Unicode ranges. Full Vim and Helix behavior, nested macros, multiple selections and configuration remain open.
- Mutations rebuild the grapheme index for the whole document. Large-file typing needs separate measurements. Playback relies on the history owner's pending edit list. Preserve that transfer contract when the history API evolves.
- The pilot uses the existing Unicode bridge. The private seed stayed outside Git and worker contexts. All roles shared an OS account, which limits isolation. Rollback is the unchanged Rust editor.
- The next proposed trial should compare an 80 × 24 grid, cursor, styles and scroll position after a short editing sequence. Freeze frame and motion checks before implementing the renderer. Add splits once a single view agrees.

## Run record

Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, baseline commit `1482419`, draft `a05b21e`, scored source `033717515ce8e868ad682ff1e500cbacff979ae3`. The baseline SHA-256 is `ff28fc411ede0bd1e24c60b61cae0f32c95b9905dad1efb005a1c989aaf1b11d`. The [reproduction guide](../../phase5/README.md) distinguishes local public checks from coordinator scoring.

Apple Silicon macOS, K1 v2026.12.02, Rust 1.99.1 and Python 3.13.16. The trial ran from 20:01:28 to the scored timing at 20:20:27 UTC on December 21, 2026, or 18 minutes 59 seconds. Four roles covered coordination, translation and two reviews. No hosted fleet ran. Human time and model costs were unavailable.
