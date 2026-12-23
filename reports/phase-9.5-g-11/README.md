# Phase 9.5G.11 · Inlay hints

**Red's unmodified inlay hints plugin now shows type and parameter labels at the ends of visible lines.** Try the [offline example](../../README.md#try-inlay-hints). Change `12` to `12.5` to see `i32` become `f64`. The [fixture](../../examples/inlay-hints/server.py) recognizes sample expressions locally. It does not perform full Rust type inference.

## What runs where

- **Editor.** One [startup grant](../../src/cli/README.md#inlay-hint-permission) exposes the visible line numbers, buffer index and two theme colors. The [snapshot](../../src/plugins/snapshots.k1) and [renderer](../../src/ui/render.k1) agree on the visible range, including the last row while inserting. The server configured with `--lsp` receives the active document, including unsaved edits.
- **Guest.** The original Lua script requests the visible lines at activation. A configured section prompts a second request. The [worker](../../native/plugins/src/inlay.rs) stages requests until registration succeeds, retains the latest callback and runs the original timer and formatting logic. Changes schedule a 120 ms refresh. A failed request clears hints and can cause up to eight 500 ms retries.
- **Language client.** [K1](../../src/language/inlay.k1) owns request IDs and deadlines, validates UTF-16 positions and strips server metadata. Label parts can supply text. The grant cannot apply edits or execute commands from a label. [The host](../../src/plugins/inlay.k1) checks the current file, revision, view, theme and plugin generation before delivery and publication.
- **Display.** The guest sorts hints by UTF-16 offset and groups parameter and type hints per logical line. The K1 grid paints italic text after the last visible segment. Notes cannot change source bytes, caret position, wrapping or undo history. The host cancels outstanding work and clears the layer when the owner retires.

## Baseline

G.10 ended at `0837de5`. The [first comparison](../../phase95g11/baseline.json) at `8335841` used pinned Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` and a local stdio peer. In the input `// 😀 abcd`, UTF-16 character 4 lies inside the emoji's surrogate pair. Rust displayed the hint because its guest sorts by offset. The pilot's [contract](../../phase95g11/contract.md) requires K1 to reject invalid positions.

The [versioned baseline](../../phase95g11/baseline-v2.json) at `804af53` keeps this difference visible. The [revision driver](../../phase95g11/revision.py) repeats 17 unaffected cases unchanged, adds three valid positions around the emoji and generates a new reserved cohort. The original invalid case still runs in the review suite. No reserved input was scored against the draft. Two debug and two optimized Rust runs agreed. The checks rejected 14 altered outcomes and a guest with a changed type separator.

## Review and repairs

Two independent readers tested draft `0f43618` and tried to reproduce each other's findings. The coordinator reproduced the differences and integrated one repair round at `f32bc50861a44c2d312a5cb98903e087759cca60`. See [reproduction cases](../../phase95g11/review_hints.py).

| Trigger | Draft behavior | Repair |
| --- | --- | --- |
| Empty or comment-only configuration section | Only one request went out. | Preserve table presence and issue the configured second request even when parameter labels are off. |
| Type label containing a standalone zero-width character | The adjoining letters touched. | Reserve one blank cell. Preserve combined characters and emoji sequences. |
| A 65,533-byte label | The four-byte prefix took the layer over its budget and retired the worker. | Trim the longest formatted row at a grapheme boundary. A later edit still receives hints. |
| Append a newline at EOF and stay in Insert mode | The request excluded the new visible row. | Share the last displayed line calculation with the renderer. Invalidate the extra row when it disappears. |
| Scroll horizontally beyond the end of a shorter line | Its hint vanished. | Clamp the end position to the first content cell. |
| Search into another viewport and return | Hints could disappear indefinitely or an old response could paint after returning. | Invalidate on each silent view jump. Refresh only the hint owner and reject old responses. |

## Verification

[Run 17](../../migration/phase95/runs/17.md) records the revisions and hashes. See the [build commands](../../migration/README.md#phase-95g11-checks) and [worker protocol](../../phase95g11/abi.md).

| Evidence | Outcome |
| --- | --- |
| [Frozen comparison](verified.json) | All 448 candidate inputs matched Git. All 144 comparisons passed with no skips, covering 20 public and 16 reserved cases per build. Checked ranges, labels, color, italic style, cursor, mode, dirty state and disk bytes. |
| [Additional journeys](regressions.json) | 30 per build against both originals, including multipart labels, stable ordering, Unicode, switches, wrap, scroll, editing and retry. |
| [Review](review.json) | Ten checks on both Rust profiles and each K1 build. The invalid offset has explicit outcomes for both hosts. |
| [Live checks](live.json) | 70 per build, including the preview, malformed messages, forged grants, interrupted callbacks, timer replacement, lifecycle, combined plugins and stale work. Repeated on the installed pair. |
| [Worker](channel.json) | Both profiles exercised the original script with two activation calls, delayed refresh, eight retries, stale callbacks, invalid decorations, and the 64-line, 24-per-line and 256-record bounds. |
| [Saving](save.py) | All four builds saved only the edited text with a visible hint and restored the original bytes after undo. |
| [Health](health.json) | 19 CLI, 11 file and configuration, and eight terminal checks per build. The clean offline build passed the same checks. |
| [Earlier suites](earlier.json) | Pinned Rust baseline, histories, keyboard, rendering, files, language services and previous plugin batches through G.10. |
| [Latency](motion.json) | Ordinary cursor p95 7.902 ms with 320 ordered callbacks. Cursor p95 3.868 ms with visible hints. Each workload ran 320 moves at 60 Hz, excluding the first 20 from timings. |

Debug, release and K1 sanitizer builds passed 65 static and 291 runtime tests each. Clang ASan instrumented 1,044 K1 functions and the native port. Both worker builds passed 52 tests each, and both text bridge builds passed four. The [macOS leak check](leaks.py) rendered six responses, reloaded the plugin six times and unloaded during a pending seventh lookup. The release editor cancelled the outstanding ID, restored the terminal and reported zero leaked bytes.

Both workloads met the 16 ms target. The two-minute wait for at least 10% idle CPU on two successive samples expired. All 12 CPU readings during the run showed 0% idle. These timings establish a pass on this host under load. They cannot establish a speedup or a typical idle-machine latency. The [CPU sample](cpu.json) records the idle readings before and during the [latency run](quiet_check.py). These are terminal timings on this Mac. The hint workload moves within the same visible range after the first hints arrive.

## Earlier suite retries

- The G.7 Rust terminal check reported a missing picker selection or count. The original failure had no frame attached. In [24 follow-up captures](frames.json), three had a title before the rows were ready. All 24 had rows at 65 ms and 300 ms. That shows a possible race, without establishing the cause of the initial failure. The unchanged G.7 suite subsequently passed all 55 comparisons per build, plus its error and edge cases.
- The batch D dialog check failed during a sanitizer run while loading the Partial test worker, before it sent its incomplete reply. [Five direct repeats](partial.json) and the entire unchanged 16-case suite passed. The original load failure remains unexplained.
- The G.5 and G.6 channel drivers stalled on long pipe transfers. The [file-backed replay](replay_channels.py) passes the same bytes to the same executables with the same six-second timeout, output decoder and assertions. Both profiles passed. Use `env -u NO_COLOR python3 -B reports/phase-9.5-g-11/replay_channels.py` after building the workers.
- The G.5 `16G` wrapped-line comparison still shows 12 guides in Rust and 22 in K1 on the initial frame. That inherited case stays separate from inlay hint comparisons.

## Limits and rollback

- **Scope.** Hints belong to the focused pane. The viewport, progress and inlay grants require distinct owners. The script processes at most 256 records, 64 visible rows and 24 hints per line. The host limits label content to 64 KiB and 4,096 parts. The formatted layer has a separate 64 KiB budget. General decoration APIs, interactive label actions and live providers remain open.
- **Differences.** K1 removes stale annotations immediately after edits and requests a fresh range after resize or horizontal scrolling. Rust may retain the old drawing. The pilot rejects split-surrogate positions and suppresses raw server errors. A very large burst of individual keystrokes can fill the existing callback queue. A reviewer observed the draft preserve all 260 input characters and refresh after the burst. The [G.5 wrapped-line guide difference](../phase-9.5-g-5/README.md) remains separate from inlay comparisons.
- **Coverage.** The [inventory](inventory.json) records eight working bundled workflows and five blockers. [Worker diagnostics without grants](diagnostics.json) run separately from the authorized workflow tests. Both original profiles passed 39 bundled tests each. Of 258 API entries, 138 have partial evidence and 120 remain open. The [full Phase 9.5 gate](../../ROADMAP.md#phase-95-acceptance) remains closed.
- **Rollback.** Omit the script and grant to disable hints. Restore both saved G.10 executables or rebuild from `phase-9.5-g-10`. Files do not require conversion.
