# Phase 9.5G.19 · Open a selected project result

**Press Enter on a completed search result to open it in the current pane.** The [demonstration](../../README.md#open-a-search-result) creates a temporary Rust project. Run `:ProjectSearch`, type `stroke` and wait for four matches. Enter on the first row opens `canvas.rs` at line 8, column 12. Use `:bp` to return to `main.rs`.

## Permission and ownership

1. **Enable navigation.** [Startup](../../src/main.k1) requires both `--grant-project-search OWNER/COMMAND` and `--grant-project-open OWNER/COMMAND` on the same explicit Lua script and command. Search alone remains read-only. The additional permission allows opening the selected file in the current pane and recording the query in the plugin’s history.
2. **Bind the choice.** The [K1 picker](../../src/plugins/project-open.k1) waits for an acknowledged final list. Enter freezes the handle, query sequence, request ID, one-based row index and match ID. The picker remains modal while a reply is pending. Escape or Ctrl-C cancels the choice. Additional selection and typing cannot edit a document during that interval.
3. **Run the original Lua callback.** The [worker adapter](../../native/plugins/src/project_search.lua) runs [Red’s handler](../../reference/plugins/project_search.lua#L288). It captures the history change, picker closure and location. It returns one proposal after command completion. K1 requires a live instance, the original command and exact agreement with its own stored target. The worker cannot substitute a file, offset or direction.
4. **Check the file again.** The [native scanner](../../src/platform/walk.c) fingerprints the path, file bytes and identities of the file and its ancestor directories. It repeats the visibility checks and reads through held directory descriptors. Only the bytes from the verified descriptor reach a new editor. K1 reuses a matching clean buffer. A dirty, stale, renamed, replaced or newly ignored target leaves the source in place.
5. **Remember and display.** K1 stages the destination and validates cursor placement before updating the owner’s [storage](../../src/plugins/storage.k1). The trimmed query moves to the front of a per-root list of up to 100 entries. History stays in memory unless the caller supplies `--plugin-state`. If that save fails, the editor releases the staged destination. The [workspace](../../src/cli/workspace.k1) owns publication, buffer selection and view state.

## Review and repairs

The starting point was G.18 at `91e9109`. Both Rust profiles at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on 22 public and 16 reserved journeys. The [baseline](../../phase95g19/baseline.json) at `d17ff40` caught 15 observation faults and a modified callback that always opened column zero. Two independent readers challenged draft `a7ac183` and reproduced one another’s findings.

| Finding | Reproduction | Resolution |
| --- | --- | --- |
| Behavior reader, line endings | A result after a bare carriage return, VT, FF, NEL or Unicode separator appeared past the end of the corresponding editor row. The draft refused the file. A regex matching the end of a CRLF row exposed the same issue. | Red counts LF rows during search. Its editor clamps to the same numbered logical row, removing only the final LF for placement. G.19 applies that rule to validated project selections. Ordinary picker bounds remain unchanged. |
| Ownership reader, numeric types | A modified Lua callback replaced the selected column with an equal-valued float. Lua equality accepted it. | Validate integer types as well as exact field and value equality. The worker rejects both line and column substitutions on their own turn. |
| Ownership reader, inherited Rust panic | The byte regex `(?-u:\x9f)orchid39` starts inside the two-byte character `ß` in `hello ßorchid39`. Rust release recorded history and exited with status 101 at [byte_to_grapheme](../../reference/src/unicode_utils.rs#L200). | K1 checks both the source and the clamped UTF-8 boundary. It rejects a partial scalar without opening a file or writing history. A subsequent valid query works. The inherited failure is outside the matched totals. |

The [review suite](../../phase95g19/review_open.py) retains the delimiter, history, dirty source, split focus and recovery cases. The [boundary checks](boundaries.py) exercise both the malformed byte offset and a complete-scalar control.

## Verification

Candidate `7b111bff4234fb5d6a28b71b0914757d637514b9` was frozen before private scoring. See [run 25](../../migration/phase95/runs/25.md), the [contract](../../phase95g19/contract.md), [protocol](../../phase95g19/abi.md) and [reproduction steps](../../migration/README.md#phase-95g19-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | 603 input hashes matched Git. Each native build passed 22 public and 16 reserved comparisons. All 152 passed without skips. |
| [Additional comparisons](regressions.json) | 28 per original profile and K1 build. Includes multibyte prefixes, repeated rows, query replacement, regex syntax, cancellation and reuse. |
| [Review cases](review.json) | 15 common cases per Rust profile. Each K1 build ran those and 12 additional safety checks. |
| [Live checks](live.json) | 81 per editor build and again on the installed pair. Includes changes after Enter, delayed replies, substituted fields, worker loss, dismissal and private state. |
| [Worker channel](channel.json) | Both worker profiles passed selection, cancellation and 28 immediate rejections. |
| [Direct terminal](terminal.json) | All four editors restored the terminal after open, refinement and interruption during idle and busy search. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards and eight direct terminal checks per build. A separate clean offline build passed. |
| [Earlier suites](earlier.json) | Original baseline, history, keyboard, rendering, files, language services and previous plugin batches through G.18. |
| [Latency](motion.json) | Cursor p95 0.369 ms, query echo p95 0.447 ms and Enter to destination p95 1.946 ms. The demo search reached its final count in 113.9 ms including the 100 ms delay. |

The cursor workload delivered 320 ordered callbacks. The input test measured 120 visible edits. Both used 60 Hz with 20 warmups. The 16 ms limit applies to ordinary cursor movement. Enter timing used 25 openings of the same target with five warmups. The [CPU samples](cpu.json) showed 29% and 42% idle before the run and 29–64% idle during it.

Debug, release and K1 sanitizer builds each passed 80 static and 375 runtime tests. Clang ASan instrumented 1,208 K1 functions and the native port. Each worker profile passed 67 tests and each text bridge profile passed five. The [macOS leak test](leaks.py) completed six open, return and plugin reload cycles, restored terminal settings and reported zero leaked bytes.

## Earlier suite retries

G.15’s `vsplit-hidden-b` captured the first body line in Rust debug while the second bar was still loading. Three isolated repeats per Rust profile agreed. G.9 timed out waiting for a settled Rust workspace symbol picker. In G.17, the harness timed out starting and then closing a disposable tmux session. I confirmed its socket and stopped the two hung test processes.

G.4’s Rust debug run received the quit command while still in Insert mode in `dirty-selection`. G.5’s `wrapped-jump` saw the initial frame twice before the first motion appeared. Under CPU contention the original `50j` took 762 ms to display. The same movement took about 129 ms after reducing concurrent work. These were pre-existing terminal comparisons and the original expected results stayed fixed. All five affected scripts passed unchanged on rerun. The other earlier suites passed too, including both large symbol boundaries.

## Limits and rollback

- **Scope.** Only a completed query in the current pane can open a result. New splits, exporting to panels, filter controls and recalling a query with a shortcut remain outside this grant. Use trusted scripts. The worker is a separate process without an OS sandbox.
- **Safer rejection.** Unlike the Rust plugin’s eager history write, K1 records history only after validating the target. Unsaved edits to the destination require an explicit decision by the user. A changed file requires a fresh search. K1 preserves unsaved source text and its undo history.
- **Limits.** The [G.18 scanner limits](../phase-9.5-g-18/README.md#limits-and-rollback) remain. This batch targets Apple Silicon macOS. The fingerprint and physical filename checks depend on macOS APIs. Platforms without these checks are outside the tested scope.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) run in their tested scope. Agent, Git and neotree remain blocked. Both original profiles passed 39 shipped tests. [Unprivileged diagnostics](diagnostics.json) are separate from granted commands. The 258-entry register still has 145 partial and 113 open entries. The G.5 wrapped-center guide difference and the large debug picker’s risk of timeout under heavy load remain.
- **Rollback.** Remove `--grant-project-open` for preview-only search. To return to G.18, restore both saved executables or rebuild the editor and worker from `phase-9.5-g-18`. Existing history remains in the plugin’s private storage format.
