# Phase 8 · Workspace search and language tools

**The Phase 8 pilot passed.** The native editor supports literal workspace search, syntax colors and two optional local services. The next roadmap decision covers plugins, Husk, Lua and agent tools.

## What changed

Open a copy of a source tree with `./bin/red-k1 --root src src/editor.k1 src/app.k1`. Try `:grep editor`, then `:cn` and `:cp`. The [command guide](../../src/cli/README.md#workspace-and-language-tools) explains how to opt into a local formatter or language server. External tools are off by default. Saving still requires an explicit write.

| Feature | Code | Behavior |
| --- | --- | --- |
| Highlighting | [Syntax](../../src/language/syntax.k1) and [rendering](../../src/ui/render.k1) | K1, Rust and JSON get colors by extension. Each file caches tags until its revision or language changes. Selection and cursor styles take precedence. |
| Search | [Matcher](../../src/language/search.k1), [navigation](../../src/cli/tools.k1) and [walker](../../src/platform/walk.c) | Search saved UTF-8 files under the chosen root, visit one result per line and skip stale matches. Escape and replacement cancel pending work. |
| Formatting | [Jobs](../../src/cli/tools.k1), [UTF-16 validation](../../src/language/edits.k1) and [input](../../src/editor/input.k1) | Apply the complete valid result as one undoable transaction. The external formatter takes precedence. A stale reply, invalid batch or failure leaves the buffer alone. |
| Language server | [Client](../../src/language/server.k1), [notifications](../../src/language/notifications.k1) and [process adapter](../../src/platform/services.c) | Track one active document, send versioned full or incremental updates, publish diagnostics, and negotiate save payloads. Use local stdio with bounded, nonblocking pipes. |

## Evidence

The [contract](../../phase8/contract.md) starts at Phase 7 (`b0373ba`) and pins Red at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. The [Rust probe](../../phase8/oracle.rs) calls the existing Red implementations in disposable workspaces. Full and incremental synchronization additionally use Red's own CLI and an independent server that reconstructs text from UTF-16 changes. An early mixed-feature probe timed out, so each feature group ran in its own process before freezing expectations. Both debug and release repeated twice with identical observations.

The [baseline](../../phase8/baseline.json) was committed at `040007c`. The public set includes 24 comparisons and two terminal synchronization traces. All 11 comparator faults were rejected. The coordinator kept the seed for 24 additional cases outside Git. Reviewers saw the public inputs only. The initial implementation was `257b08b`. The final source for scoring was `d67b4338020c7c36777db2532f7744cf8aa40cad`.

## Results

[Source and build hashes](verified.json) cover 81 files, four editors and four matching adapters. All required comparisons and checks passed with zero skips. Counts are per build unless noted.

| Check | Result |
| --- | --- |
| Debug, optimized and K1 sanitizer tests | 17 static and 70 native tests each |
| Independent Clang ASan | 432 editor functions and 87 adapter functions instrumented. Native host sources built with ASan. |
| [Rust comparisons](verified.json) | 26 public and 24 held-out cases in each of four builds |
| [Additional regressions](regressions.json) | 19 checks for navigation, spans, colors, delayed initialization, failure and timeout |
| [Live terminals](live.json) | 11 checks including actual ANSI colors, undo, redo, diagnostics, URI escaping, save, teardown and cancellation. An edit appeared before the slow fixture was released. |
| [CLI, files and terminal safety](health.json) | 14 CLI checks, 11 file and setting checks and 8 PTY checks, including signal handling and resize |
| Earlier coverage | 24 Phase 7 journeys with 95 states, 13 saved-byte comparisons and five file and input regressions |
| [Key to terminal flush](motion.json) | 320 verified motions at 60 Hz on highlighted Rust. After 20 warmups, the median was 0.351 ms and p95 was 0.666 ms, below 16 ms. |

- **[Baseline and earlier phases](earlier.json).** Red passed all 30 original observations twice per profile. Keyboard comparisons covered 95 visible, 627 review, 12 correction and 81 architecture cases. The grid checks covered 47 visible, 112 review, 12 correction and 119 architecture cases. The preview passed 12 interactive sessions and 53 exact flushes. Malformed input checks rejected all 14 keyboard and 19 screen streams per build. The architecture and Unicode category checks passed.
- **Native checks.** [The OS port tests](../../phase8/port.py) passed with ASan and UBSan, including fragmented input, output caps, backpressure and cancellation. macOS `leaks` reported zero leaked bytes after editing, switching files, searching, formatting and shutting down a local server. This is a single exit check.
- **Standalone build.** A separate offline build from the application sources, C port, Unicode bridge, build script, Cargo manifest and lockfile passed the CLI, file and PTY checks using cached dependencies. The staged `bin/red-k1` came from the scored release and linked only libSystem dynamically. Its SHA-256 is `9def0d6a62c43b3787cb4c3d82ffaf687f7fedb5a93b388cf7f3282a665ac3ea`.
- **Time.** The trial started at 23:36:13 UTC on December 21, 2026. The scored build was staged and tested by 23:56:54 UTC, 20 minutes and 41 seconds later. The budget was eight hours.

## What the reviews found

Two readers reviewed behavior and resource ownership independently, then tried each other's examples on all four builds. Both reproduced four search and color observations and four save observations. All eight were confirmed. The [additional regressions](../../phase8/regressions.py) are separate from the original comparisons.

- **Saves during startup.** A single pending flag dropped repeated saves, lost saves when switching buffers, used later text and ignored disabled save notifications. An ordered queue now owns the necessary document images. The server sees each save at its original position with its negotiated payload. Red's own `did_save_honors_negotiated_options_and_queued_initialization` unit test passed in debug. A follow-up test holds the server for 600 ms after `:wq`. Pending saves retain the original four-second startup deadline. A session without pending saves allows up to 100 ms for initialization on exit.
- **Search.** A UTF-8 BOM changes the absolute cursor offset but does not count in first-line match ranges. Root ignore patterns now trim unescaped trailing spaces. Navigation skips rows invalidated by edits and stops if there is no valid destination. The Rust adapter compares spans. Terminal tests cover navigation separately.
- **Colors.** JSON numbers stay plain and escape prefixes get literal colors. Regression tests compare visible styles at each byte. Red has no bundled K1 grammar here, so the K1 colors have direct terminal checks.

One repair round covered these changes. The coordinator fixed the file walker. The translator fixed the K1 code. A public build in progress when the shutdown logic changed was discarded by the source hash check and rebuilt. There were four roles including the coordinator, no paid fleet and no live services. The agents shared the checkout under separate task instructions. The review process did not use OS-enforced isolation.

## Limits

- The comparison covers the documented Apple Silicon macOS pilot. Highlighting is lexical. Grammar equivalence, nested ignore rules, regex search, automatic tool discovery, completion, refactoring and workspace edits remain outside scope.
- Search visits up to 500 matching lines and keeps 256 spans per line. It reads saved regular files up to 512 KiB. The walker skips hidden entries and links, limits depth to 64 and accepts simple patterns from root ignore files.
- The native tool interface takes absolute executable paths without arguments. Use a trusted wrapper for tools requiring flags. Formatter output is limited to 512 KiB. The LSP port limits messages to 4 MiB and queued bytes to 8 MiB. Initialization retains at most 4,096 events within its 8 MiB budget. A failed server does not own document edits or saves.
- The POSIX port and pinned Rust Unicode archive remain build dependencies. A K1 LLVM verifier failure during development was resolved by separating input dispatch from the loop. [The ASan build helper](../../migration/phase65/validate.py) translates LLVM infinity spellings to equivalent IEEE constants for Apple Clang. This affects diagnostic assembly only.

See [the reproduction steps](../../migration/README.md#phase-8-checks). The original Rust checkout and earlier phase snapshots remain available. To return to Phase 7, build the `phase-7` snapshot in a separate checkout and use its binary on copies of test files.
