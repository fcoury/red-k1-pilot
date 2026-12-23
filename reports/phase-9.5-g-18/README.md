# Phase 9.5G.18 · Find in Files

**Search the saved contents of a project and preview matching lines.** In the [disposable demo](../../README.md#find-in-files), run `:ProjectSearch`, type `stroke`, then press Down. The four matches come from three files. The generated file in the ignored directory stays out of the list. Append `[(]3` to narrow the result to `sky.stroke(3);`. Escape dismisses the picker.

## Permission and ownership

1. **Authorize one command.** [Startup](../../src/main.k1) resolves the explicit Lua script and command named in `--grant-project-search OWNER/COMMAND`. The existing file grant remains separate. No general search event, navigation, document edit or panel permission follows from this option.
2. **Debounce the query.** The [K1 picker](../../src/plugins/project-picker.k1) clears rows when the query changes and owns the 100 ms delay. It verifies the owner, generation, command, dialog, sequence and request ID. The [Lua adapter](../../native/plugins/src/project_search.lua) runs the original [plugin](../../reference/plugins/project_search.lua), including its query, timer, first-match, completion and cancellation handlers.
3. **Read the project.** A [file query](../../src/plugins/file-queries.k1) owns the scan, one compiled [line matcher](../../native/search.rs) and the retained matches. Directory traversal uses held descriptors. K1 yields on the first result and scans in bounded turns. It sends the first matching row and later the completed list. The final order is by relative path and line.
4. **Publish only current results.** The callback must acknowledge the expected status and row count. K1 paints its own retained rows and one-line preview. The editor never opens a path supplied by the worker. A new edit or dismissal cancels the previous scan. A queued reply must finish under the old sequence before the next turn. The active buffer and its undo history stay in the editor.

## Review and repairs

The split color fix is saved at `02edbfa` on `phase-9.5-g-17-colors`. Both original Rust profiles at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on the public and reserved cases. The [baseline](../../phase95g18/baseline.json) was committed at `e9f8f57`. The comparator rejected 13 altered observations and a modified guest that over-reported the count.

Two readers independently challenged draft `dc502b9`. They reproduced each other’s findings using real terminals and direct worker messages. One repair round retained the [review cases](../../phase95g18/review_find.py).

| Finding | Reproduction | Correction |
| --- | --- | --- |
| Behavior reader, regex | Search for `^$` on a blank line, `\x41mber` or `\S+mber` in differently cased words, or `\n`. The draft skipped zero-width matches, inferred case from syntax and accepted a line terminator. | Use Red’s pinned `grep-regex` and `grep-matcher` primitives. Compile once per query, preserve empty spans, reject forbidden bytes and keep byte positions distinct from display highlights. |
| Behavior reader, clipping | A long basename or directory could hide all matching text. The normalized row parser could miss both rows. | Reserve eight cells for detail when available and check the selected terminal row directly. |
| Ownership reader, ignored paths | A nested ignore file, a repository exclude or `lib/**/a.txt` could leave an excluded file searchable. | Load rules through directory descriptors, expire them on ascent and match globstars across directory components. Each case retains an allowed control file. |
| Ownership reader, private state | Rename the state file after opening the project. A path check alone allowed its contents into the result. | Exclude the loaded file identity from enumeration and reads. Track the new identity only after a successful state save. Exercise startup, replacement, creation and update. |
| Ownership reader, callbacks | The worker accepted extra fields, fractional identifiers and inconsistent totals. The behavior reader found that EOF could mask acceptance. | Validate each event and require immediate rejection at the offending turn in the [worker replay](../../phase95g18/channel_find.py). |

## Verification

Scored candidate `3853066755663d354c1f3de6ee8b1e62cff31748`. See [run 24](../../migration/phase95/runs/24.md), the [comparison agreement](../../phase95g18/contract.md), [protocol](../../phase95g18/abi.md) and [reproduction commands](../../migration/README.md#phase-95g18-checks).

| Evidence | Result |
| --- | --- |
| [Frozen cases](verified.json) | All 586 input hashes matched Git. Each of four native builds passed 22 public and 16 reserved journeys. All 152 comparisons passed with no skips. |
| [Additional searches](regressions.json) | 24 per Rust profile and K1 build, including smart case, regex groups, UTF-8, CRLF, replacements and multi-file membership. |
| [Review cases](review.json) | 18 per Rust profile and 22 per K1 build, including four K1-specific private state checks. |
| [Live checks](live.json) | 93 per K1 build and a repeat on the installed pair. Includes forged callbacks, held replies, changed queries, cancellation, denied grants, path scope, truncation and worker loss. |
| [Protocol](channel.json) | Both worker profiles rejected 25 invalid transcripts on the offending turn and passed the first-match, replacement, cancellation and limit cases. |
| [Terminal](terminal.json) | Each build restored the terminal on dismissal, refinement and SIGTERM during idle and pending queries. The [root substitution check](root_check.py) rejected a replaced parent in all four builds on this Mac. |
| [Health](health.json) | Each build passed 19 CLI checks, 11 guards and eight direct terminal checks. A clean offline build passed. |
| [Earlier suites](earlier.json) | Rust baseline, history, keyboard, rendering, files, language services and plugin trials through G.17. |
| [Timing](motion.json) | Ordinary cursor p95 was 0.439 ms. Query echo p95 was 0.847 ms. The demo query reached four final matches in 105.7 ms including the 100 ms delay. |

The cursor check required p95 below 16 ms and delivered 320 ordered callbacks. Query echo measures the edited text actually reaching the terminal. It used 120 keystrokes. Both runs used 60 Hz and excluded 20 warmups. The [CPU samples](cpu.json) show 41% and 34% idle just before the run and 31–64% idle during the measurements.

Debug, release and K1 sanitizer builds passed 78 static and 368 runtime tests each. Clang ASan instrumented 1,189 K1 functions and the native port. Each worker profile passed 66 tests. Each text bridge profile passed five tests. The [macOS leak test](leaks.py) exercised six search, refine, dismiss and reload cycles, restored terminal settings and found zero leaked bytes.

## Earlier suite retries

G.15’s first Rust debug observation in `move-16-0` showed one pane while release already showed two. The same issue recurred in `move-10-1`. A separate `vsplit-long` sample showed a body row before the second bar appeared. Later frames agreed. Three isolated repeats per Rust profile per case agreed. The original 46-case review and 37-case comparison passed under lighter load.

G.7’s Rust capture of `rank-21` stopped mid-label before the symbol position appeared. Two repeats per original profile contained the full label and position. The unchanged 55-case suite passed. Neither earlier comparison had reached K1 at the point of failure. Keep full-frame checks in future drivers. No earlier expectation or deadline changed.

## Limits and rollback

- **Read-only scope.** Enter does not navigate. Selection, opening a split from a match, filter toggles, history, saved filters, export and pane restoration remain outside this batch. The adapter accepts the original plugin’s restore and panel registrations but does not deliver those topics.
- **Files.** The grant shares matching saved text and locations with a trusted Lua plugin. Use an explicit root. Search skips files over 512 KiB, binary data, invalid UTF-8, hard links, symlinks and hidden entries. The original Rust scanner can find matches in larger files. Ignore support covers the tested local rules. Git configuration and ignore precedence still have gaps. The parent substitution test covers the macOS path guard.
- **Results.** Patterns are limited to 4,096 UTF-8 bytes. Search keeps up to 500 matching lines, 256 spans per line, a 2,048-byte detail window and a 2 MiB aggregate response. The Rust scan can return a different first file or truncated subset. The preview uses the saved matching line. Error text, key hints, layout, tab rendering and page size can differ from Rust.
- **Compatibility.** [Ten of 13 workflows](inventory.json) run in their tested scope. Agent, Git and neotree remain blocked. The two Rust profiles each passed 39 shipped tests. [Unprivileged diagnostics](diagnostics.json) remain separate. The register has 145 partial and 113 open entries. The inherited wrapped-center guide difference remains. The debug symbol picker can time out under CPU contention.
- **Rollback.** Remove `--grant-project-search` and the project search startup plugin. To restore the previous executable pair, rebuild both programs from `phase-9.5-g-17-colors` or use the saved pair. The [dependency plan](../../ROADMAP.md#dependency-retirement) records the temporary Rust matcher extension.
