# Phase 9.5D · Interactive plugin dialogs

**The modal UI trial passed.** A Lua command can ask for a choice, text, confirmation or a draft while K1 keeps the editor responsive. [Try the examples](../../README.md#try-plugin-dialogs). Full [Phase 9.5 compatibility](../../ROADMAP.md#phase-95-acceptance) remains open.

## What changed

- [JumpBuffer](../../examples/dialogs/picker.lua) is Red's unmodified Lua picker template, distributed under [Red's license](../../native/plugins/RED-LICENSE). It lists open buffers, filters them and switches to the chosen buffer with an explicit workspace grant. Escape leaves the editor on the original file.
- [InsertNote](../../examples/dialogs/notes.lua) takes a snapshot, asks for a note type and text, and shows a confirmation with Cancel selected. Approval submits one revision-checked edit. Normal undo reverses the insertion. The example never saves implicitly. The same script's Compose command demonstrates a callback without document access.
- The [worker](../../native/plugins/src/dialogs.lua) retains the Lua objects and handlers. The [task queue](../../native/plugins/src/bindings.lua) drains ready callbacks first. A new dialog silently replaces an earlier pending one. K1 receives only presentation and search fields. After filtering it returns the original row index, preserving identity even when labels repeat.
- The [K1 host](../../src/plugins/dialog-host.k1) owns focus, document binding, generation and remaining timeout. It copies prompt data out of the incoming frame and checks the stream during the wait. [Input](../../src/plugins/dialog-input.k1) consumes arrows, text and paste. The [grid](../../src/ui/dialog.k1) and cursor movement use [the same wrapped lines](../../src/plugins/dialog-layout.k1). A new generation cannot receive the old one's answer.

## Evidence

The prior checkpoint was `84fd758`. The [reference](../../phase95d/baseline.json) at `00c10d0` uses Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, host API 0.23.0. Both original CLI profiles agreed twice in fresh homes. The comparator rejected ten injected faults. It also detected a modified JumpBuffer that always opened the first buffer.

Two independent readers challenged `d4775f3` and cross-checked the findings. One repair round produced `774a505`. The final test-only commit `4fa4d86f6854c82430ebaed1764b5270de5a77f2` keeps both cancellation outcomes. [The findings](../../migration/phase95/FINDINGS.md#batch-d) cover callback order, replacement, Lua cancellation results, picker search, row identity, metadata and composer movement. All 175 scored inputs matched the final commit.

| Check | Result |
| --- | --- |
| [Original CLI versus K1](verified.json) | 40 public and 24 reserved journeys per build. Compared title and requested screen text, submitted result, dismissal, active file, contents and revision. |
| [Additional comparisons](regressions.json) | 47 per build covering review findings and controls, including replacement from a pending callback. |
| [Terminal behavior](live.json) | 16 per build covering visible selection, confirmation and undo, ungranted access, dirty files, resize, paste, history, scrolling, long messages, delay, premature output, disconnect and post-dismissal timeout. |
| [Worker protocol](../../phase95d/channel_d.py) | Both profiles passed nested request, identity, private payload, malformed answer and cancellation checks. Each worker profile passed 28 native tests. |
| Native checks | K1 debug, optimized and sanitizer builds each passed 31 static and 132 runtime tests. Clang ASan instrumented 672 functions plus native C. Each Unicode profile passed two tests. |
| [Standalone editor](health.json) | 19 CLI, 11 guard and eight PTY checks per build. A clean offline build passed the same smoke checks. |
| [Earlier suites](earlier.json) | Protected Rust, history and lifetime, keyboard, grid, file, language, plugin host, document, workspace and package checks passed. |
| [Input response](motion.json) | With both engines and the visits package active, 320 motions arrived in order at 60 Hz. Excluding 20 warmups, median 0.953 ms and p95 4.982 ms against a 16 ms limit. The separate 1,000-row picker measured 0.362 ms p95 over 101 measured keypresses after 20 warmups and submitted the second item. |

The initial p95 was above the earlier Phase C measurement. [Six additional runs](paired.json) alternated builds in the order C, D, D, C, C, D using both verified binary pairs, the same pinned script and the same 320-motion workload. All six passed with ordered delivery. The median of three p95s was 5.500 ms for C and 3.670 ms for D. The results varied substantially across runs and do not establish a speedup or a consistent regression.

The editor-only macOS leak probe reported zero leaked bytes and restored the terminal after eight cycles of cancellation, submission, editing and plugin replacement. The installed pair matched the scored programs. The preview exercise switched to the notes source and back, confirmed a note, undid it and verified all three files on disk. No required comparison failed or was skipped. See [reproduction commands](../../migration/README.md#phase-95d-checks) and [run 4](../../migration/phase95/runs/4.md).

## Remaining work

- This trial covers ordinary Lua commands, a single modal resource and selected callbacks. Picker updates apply before presentation. Live providers, post-display updates, all callback kinds, mouse control, previews, exact ranking on ambiguous paths and the full Vim composer are open. Long confirmations indicate clipping. The terminal layout follows the pilot's existing grid and themes.
- The [coverage register](../../migration/phase95/coverage.tsv) keeps panel and workspace focus, decorations, overlays, bars, signs, theme resources and other unimplemented UI APIs open. The [follow-up plan](../../migration/phase95/PLAN.md#follow-up-from-run-4) preserves this work before the full gate.
- The editor uses an optional Rust-hosted Lua and Husk worker. Only trusted local fixtures ran. There was no live agent or external account. Reviewers used separate scratch areas under one OS account.

To roll back, restore the paired editor and worker from `phase-9.5-c` and omit plugins that depend on the new dialog API. This change adds no persistent data format.
