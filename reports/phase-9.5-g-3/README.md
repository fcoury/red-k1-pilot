# Phase 9.5G.3 · Session restore readiness

**Red's unchanged session_restore.lua can now reopen a saved single-pane workspace in K1.** The [demo](../../examples/session/preview.py) creates two disposable files and a prepared snapshot. Try [the walkthrough](../../README.md#try-session-restore). Explicit file arguments take priority. Automatic capture on exit remains open.

## What changed

- **Readiness.** [Startup](../../src/main.k1) records the number of path arguments independently of the open files. A ready listener can yield for configuration and read its own plugin storage. No listener gains document editing or storage writes. Only the explicitly authorized owner receives the working directory during readiness.
- **Authority.** The [worker](../../native/plugins/src/lua.rs) checks that Lua submitted the same value it received during the current ready turn. It permits the bundled version 1 conversion to empty panels. Only the entry key crosses back to the editor. [K1](../../src/plugins/restore.k1) checks the live generation, prior read, startup permission, working directory, pending input and pristine scratch. It reads its own stored snapshot. Typing, pasting or opening a command cancels the pending restore even when an undo later makes the buffer clean.
- **Files.** The [native reader](../../src/platform/walk.c) opens direct children of the actual working directory without following links. It checks the file descriptor against the allowed entry and the original and current identities of the settings and plugin state files. The session uses only clean existing files, skips rejected paths and never creates a missing document. A failure with no usable files leaves the scratch intact.
- **Views.** [Snapshot decoding](../../src/plugins/restore-snapshot.k1) distinguishes the saved indices from new buffer positions. K1 stages the editors, restores cursor and viewport bounds, selects the surviving window target and checks the input and worker again before replacing the scratch. It retains the single window's wrap flag. If the target was skipped it prefers a surviving current buffer and otherwise starts at the first clean file.

## Review

The [initial comparison](../../phase95g3/baseline.json) at `465017c` used both native Red profiles at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. The same logical snapshot went into the original editor's isolated preferences and K1's private owner file. The trial loaded the same Lua bytes. The original host used a local plugin named `trial` to avoid loading other defaults. Both profiles agreed twice. The comparison rejected nine altered observations and a guest modified to choose the wrong active window.

Two independent readers challenged `91865dd` and checked each other's cases. The draft could expose private state or settings if a file moved after it was read. A malformed response could also leave a worker descendant alive. [The repair](../../migration/phase95/FINDINGS.md#batch-g3) protects descriptor identities and supervises ready workers through cleanup. It also corrects wrapping, offset reset and stale coordinates. See the [protocol update](../../phase95g3/review.md).

## Verification

All 283 scored inputs matched `0d3381fd1a16ed095766f533ba1832881e89fb3a`. The [reproduction guide](../../migration/README.md#phase-95g3-checks) and [run notes](../../migration/phase95/runs/9.md) describe the commands and decision.

| Check | Result |
| --- | --- |
| [Original terminal comparison](verified.json) | 17 public and 24 held-out journeys per build. Compared active file, visible contents, cursor, file order, dirty state and saved bytes. |
| [Additional comparisons](regressions.json) | 30 per build against both original profiles. Covered wrapping, scroll offsets, changed and shortened files, duplicate and sparse indices, Windows line endings and Unicode. |
| [Native integration](live.json) | 47 per build. Covered startup count, settings, state isolation, invalid inputs, queued keys and paste, forged calls, moved or replaced files, failed workers and the demo. |
| [Worker messages](channel.json) | Nine ready sequences in each profile matched Red with configuration reads served locally. Separate controls rejected stale and substituted replies. |
| [Physical file checks](../../phase95g3/port_test.c) | ASan and UBSan exercised descriptor reuse, identity tracking, aliases, ignore files, FIFOs, size limits, permissions and binary data. |
| [Editor health](health.json) | Each build passed 19 CLI, 11 guard and eight direct terminal checks. The standalone offline build also passed. |
| [Prior suites](earlier.json) | The Rust baseline, history, keyboard, rendering, file, language, host, workspace, dialog, service, agent, package, picker and search checks passed. |
| [Input latency](motion.json) | Editor median 0.356 ms and p95 2.753 ms. Movement in a restored file measured 0.179 ms median and 2.751 ms p95. Both met the 16 ms target. |

Debug, optimized and K1 sanitizer builds each passed 45 static and 202 runtime tests. Clang ASan instrumented 845 K1 functions and the native port. Both worker profiles passed 37 tests each. The text bridge passed four tests in each profile. No required comparison failed or was skipped. The nine registration failures in the inventory remain open.

The ordinary motion test delivered 320 notifications in order. The restored-file test verified 120 cursor destinations. Both ran at 60 Hz and excluded 20 warmups. These numbers measure input response after startup. The editor-only macOS leak check found zero leaked bytes, preserved the state file and restored the terminal after six cycles of switching files and then unloading the plugin. The installed binaries matched the verified hashes.

## Limits and rollback

- Supply a trusted startup plugin, `--grant-restore OWNER` and a private state file with a prepared `latest` entry. Keep a separate state file per working directory. The [CLI notes](../../src/cli/README.md#session-restore) explain the trust boundary. No restoration occurs through a runtime load, reload, directory discovery or agent call.
- The trial accepts version 1 or 2 snake_case snapshots with one window and up to 16 entries. It limits files to existing direct children with valid UTF-8 text of at most 512 KiB each. The pilot's ignore and sensitive-name rules apply. Existing editor settings still control half-page scroll distance.
- K1 does not import the original preferences file, resume a core recovery session, write a new snapshot automatically or restore splits or panels. The editor does not yet emit `editor:state_restored`. Warning messages omit extra diagnostic objects.
- [The inventory](inventory.json) records four working startup or command workflows and nine outstanding registration failures. [Coverage](../../migration/phase95/coverage.tsv) remains partial. No live provider was used. [G.4](../../migration/phase95/PLAN.md#follow-up-from-run-9) should address saving a clean session on exit with separate authority.
- Restore the editor and worker together from `phase-9.5-g-2` at `81900e8`. Remove the restore flag and plugin from the launch command. Startup did not migrate or rewrite the state file.
