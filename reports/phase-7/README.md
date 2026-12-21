# Phase 7 · Standalone Red K1

**The native terminal trial passed.** The scored executable opened a copy of its own [editor source](../../src/editor.k1), edited it, saved, exited and reopened it with the expected bytes. The native program uses K1 for command handling, input decoding, editing, layout and ANSI output. The POSIX port and Unicode data are linked at build time. It does not launch Python or the Rust editor.

## Try it

From the checkout root on Apple Silicon macOS, use the [build and command guide](../../src/cli/README.md). This builds a local executable. It leaves any installed Red untouched.

```fish
env -u NO_COLOR ./scripts/build.sh
./bin/red-k1 --help
./bin/red-k1
```

Type `i`, enter some text, press Escape and use `:w notes.txt`. Quit with `:q`, then reopen with `./bin/red-k1 notes.txt`. Choose a new name in a disposable folder for a first run. Ctrl-Q checks every buffer. `:q!` discards **all** unsaved edits.

## What shipped

| Milestone | Implementation |
| --- | --- |
| Startup | [main.k1](../../src/main.k1#L135) handles paths, scratch, help, version and config validation. |
| Terminal | [Input](../../src/cli/input.k1) and [paint](../../src/cli/paint.k1) handle UTF-8, paste, resize, changed rows, truecolor and the terminal caret. [The POSIX port](../../src/platform/host.c) manages raw mode, signals and OS operations. |
| Files | [File operations](../../src/cli/files.k1) track the on-disk baseline, distinguish empty and missing files and mark the history saved only on success. |
| Commands | [The command line](../../src/cli/commands.k1) handles write, Save As, force, quit, reload, edit, buffer navigation, splits and close. |
| Buffers | [The workspace](../../src/cli/workspace.k1) owns an editor per document and remembers cursor state per view. Vim supports two shared or distinct panes. |
| Settings | [The settings reader](../../src/cli/settings.k1) supports a bounded set of root values for mode, wrap, scrolling, numbering, indentation and the bundled Red dark and light palettes. |

## Verification

| Suite | Per-build result |
| --- | --- |
| Frozen public terminal journeys | 24 cases, 95 observations |
| Fresh reserved journeys | 12 cases, 45 observations |
| Review comparisons | 13 saved-byte and position journeys |
| Review safety checks | 5 checks |

- [Both original Red binaries](freeze.log) ran the 36 frozen journeys twice before application work. [The baseline](../../phase7/baseline.json) pins the cases and expected results. The comparator rejected 12 injected failures, including incorrect bytes, errors, position, order and missing states.
- [Four clean builds](verified.json) matched all 140 frozen observations each. No failures or skips. The comparison covers document rows, mode, filename, dirty indicator, cursor, active pane, specified failure classes, exit status and file bytes. It excludes incidental notices, presentation of the status bar and the encoding of terminal escapes.
- [Debug](k1-debug.log), [optimized](k1-release.log) and [sanitizer](k1-sanitize.log) builds each passed 9 static checks and 57 native tests including those 9. A separate Clang pass instrumented 299 emitted K1 functions and the POSIX port with AddressSanitizer. The precompiled runtime and Unicode archive remain outside that coverage.
- [Startup and interaction tests](smoke.json) covered 14 CLI cases and 11 checks on each of debug, release and ASan. [PTY tests](pty.json) checked source editing, reopening, paste and undo, input errors, resize, terminal restoration on SIGINT, SIGHUP and SIGTERM, and continued editing after 4,098 motions. [macOS leaks](heap.log) reported zero leaked bytes in a separate editing and save session.
- [Earlier checks](previous.json) passed four 30-case Phase 0 runs and the 815 public keyboard and 290 public screen runs. The earlier Python preview still passed 12 sessions, 53 flushes and terminal restoration. The Phase 6.5 private score remains tied to its original source.
- A separate offline build from only the K1 source, POSIX port, build script, Cargo manifest, lockfile and Unicode bridge passed the startup, file and PTY smoke tests with cached dependencies. The local `bin/red-k1` was staged byte-for-byte from the scored release build. Its only dynamic library on the test Mac was libSystem.

## Review and fixes

Two independent readers reviewed `fc7cd26`, compared each other's findings and reran their probes after one repair round. All confirmed findings in scope were addressed. [Review results](regressions.json) and [the original Red observations](../../phase7/review.json) preserve the comparisons separately from the frozen cohort.

- Editing after an Insert-mode arrow now starts a new undo and repeat group. Dot replay preserves literal pasted bytes. Helix Tab and CRLF Enter and Vim CRLF line joins now match the tested Rust behaviors. Switching buffers in a split restores that pane's cursor.
- Aliases of existing files use filesystem identity. Even forced Save As protects another open buffer. The OS port refuses a replaced parent symlink when saving to the previously resolved path.
- A partial bracketed paste introducer no longer times out into ordinary commands after CSI. A file-size limit now reaches the write failure path, preserving dirty edits, deleting the staged file and allowing normal terminal cleanup. In those two file-failure probes the original Red build followed the replaced parent and terminated on SIGXFSZ respectively. The pilot intentionally applies the stricter safety requirements.
- The motion check validates the expected status position and terminal caret after each key. A cursor-only flush on an ignored key is insufficient.

## Performance and limits

[The scored PTY run](pty.json) exercised 320 vertical motions at 60 Hz on 230 lines in an 80 × 24 terminal. It took 5.320 seconds. After 20 warmups the 300 measured keypresses had a median of 0.077 ms and p95 of **0.134 ms**, below the 16 ms budget. This measures time through terminal output, excluding physical display latency, plugins and syntax highlighting.

- Local UTF-8 files are limited to 512 KiB each. Saves use a same-directory staging file, locking and a byte comparison for ordinary writes. Replacing a file changes its inode and requires directory write access. The pilot refuses writes to links, non-regular files and files owned by another user. It cannot rule out another writer changing the target in the final check-to-rename interval. Missing filenames get ASCII-only case folding on case-insensitive volumes.
- The terminal uses a 48 × 10 minimum and 240 × 100 maximum grid. Standalone Escape has a 20 ms disambiguation interval. The config reader accepts supported single-line root settings. Full TOML, arbitrary themes, complete Vim and Helix command coverage, external file watchers, persistent recovery and non-macOS builds remain out of scope.
- **Next decision.** Phase 8 covers workspace search, syntax highlighting, formatting and language servers. No Phase 8 integration or installed editor change was made. Keep the original Red available and use copies while evaluating this build.

## Run record

[The contract](../../phase7/contract.md) started on Phase 6.5 at `1c88e37`. Original Red was `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. The baseline commit was `0d1fd66` and scored source was `ca013579898ddb901923d2195bc0082a02b270f5`. [Verification records](verified.json) contain build and source hashes. See [the migration guide](../../migration/README.md#phase-7-checks) to reproduce the run.

Apple Silicon macOS, K1 v2026.12.02 and Rust 1.99.1. About 14 minutes 26 seconds elapsed from 21:43:13 UTC to the end of scored regression runs at 21:57:39 UTC on December 21, 2026. Local coordination, one K1 translator and two independent reviewers. No hosted fleet. Human time and model cost unavailable. Generator code was visible. Reserved seeds and instantiated cases stayed outside worker contexts and Git. The shared OS account limits isolation.
