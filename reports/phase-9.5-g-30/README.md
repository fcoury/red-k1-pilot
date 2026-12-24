# Phase 9.5G.30 · Switch both visibility filters with Ctrl-E

**Proceed with G.30. Keep Phase 9.5 open.** Ctrl-E switches both hidden and ignored files in [Find in Files](../../README.md#switch-both-project-search-filters). When hidden files are off, both flags turn on. When hidden files are on, both turn off. The query, preview and matching mode stay unchanged.

## Scope and size

The action requires the same two startup grants as Alt-H and Alt-I for one project search command. It adds no new permission, native interface or stored field. [Input](../../src/cli/input.k1) recognizes byte 5 and CSI 101;5u. [The existing filter plan](../../src/plugins/project-hidden.k1) retains the order of queued operations without growing an event list. [The worker](../../native/plugins/src/project_search.lua) calls [the original guest](../../reference/plugins/project_search.lua#L254) once. [The host](../../src/plugins/project-toggle.k1) checks the response before saving both choices together.

| Code since G.29 | Added | Removed |
| --- | ---: | ---: |
| Production K1, Rust and Lua | 101 | 38 |
| K1 tests | 123 | 1 |
| Python checks in phase95g30 | 2,055 | 0 |
| Terminal, timing and leak tools | 264 | 0 |
| Disposable demo | 76 | 0 |
| **Tests and tools including the demo** | **2,518** | **1** |

Counts exclude documentation, ledger entries and generated evidence. The 328-line inventory largely repeats G.29. Future batches should call frozen runners through thin adapters, add focused cases and reference unchanged evidence. Retain the required verification and rollback.

## Review and repairs

The [frozen baseline](../../phase95g30/baseline.json) at `7459a49` matched twice per Rust profile. The comparator rejected 26 injected faults and a guest that independently inverted ignored when the flags differed. Two independent reviewers examined `3d79e5f`.

- **Conflicting shortcuts.** Rust [trims Unicode whitespace](../../reference/src/ui/picker.rs#L1243). A nonbreaking space before Ctrl-e let another guest action compete for the same key. Rust also [accepts id as an action alias](../../reference/src/plugin_contract/dialogs.rs#L67). The first repair at `8df0a3a` used private Rust normalization and checked all projected chords.
- **Unrelated actions.** That repair also rejected a valid id on the ungranted Alt-F entry. The previous worker and Rust accepted it. Both reviewers confirmed `7c41fc3` keeps the alias check scoped to granted actions and still rejects competing bindings. The preliminary worker replay was discarded and rerun. The K1 build inputs were unchanged.

## Verification

All 795 inputs matched `5da5c4b86ccadf377c0779882dd8ab3d7074b7f2` before reserved scoring. [Run 36](../../migration/phase95/runs/36.md) records hashes and [reproduction commands](../../migration/README.md#phase-95g30-checks). No G.30 cases were skipped.

| Evidence | Outcome |
| --- | --- |
| [Frozen](verified.json) | 24 public and 16 reserved per debug, release, sanitizer and ASan build. All 160 passed. |
| [Additional](regressions.json) and [review](review.json) | 32 additional comparisons and 24 Rust controls per profile. Each K1 build passed the 32 and 70 review checks. |
| [Live picker](live.json) | 88 cases per build and again on the installed editor. Includes suspended input, forged replies, cancellation, restart and permission combinations. |
| [Worker](channel.json) | Both profiles checked eight settings combinations, empty input and cancellation, and rejected 84 invalid exchanges each. |
| [Terminal](terminal.json) and [health](health.json) | 13 direct PTY journeys per build plus CLI, file, configuration and teardown checks. |
| [Earlier suites](earlier.json) | Four 30-case Rust passes, history, rendering, editing, services and plugin cases through G.29. |
| [Timing](motion.json) | Cursor p95 1.960 ms, query echo p95 2.363 ms, first search 107.9 ms including debounce. Ctrl-E to three matches p95 18.682 ms and F6 to zero p95 17.070 ms. |

The 16 ms ceiling applies to ordinary cursor motion. The harness ran 320 ordered callbacks and 120 query edits at 60 Hz, excluding 20 warmups from each set. Filter timing used the final 20 of 25 samples. The [CPU sample](cpu.json) showed 46% and 50% idle before measurement and 12–45% during it.

Debug, optimized and sanitizer builds passed 104 static and 479 runtime K1 tests each. ASan instrumented 1,298 functions. Both worker profiles passed 74 unit tests each. The [leak check](leaks.py) found zero leaked bytes after six searches, resets and reloads. Terminal state was restored. A manual replay initially sent the command before plugin load. Waiting for the load acknowledgment and each expected frame verified 0 → 3 → 2 → 0 → 3 matches, opening brush.rs at 3:8 and clean exit.

## Earlier suite retries

The [G.29 replay](../../phase95g30/previous_combined.py) preserves the 76 unaffected K1 controls and all 23 Rust controls. It checks the previous Ctrl-E refusal under each combination without both grants. The G.19 and G.20 isolated checks remain in use. Of the 175 earlier checks, 170 passed on the first scheduled run. Two failed and three following scripts ran separately. All passed without changing any G.30 inputs.

- **G.20 split actions.** The debug worker reported a command failure before the 500-row picker filled. Five focused runs across the four builds completed. The original live suite then passed all 98 checks per build. The 19-case split replay and 32 extra comparisons passed as well.
- **G.16 language-server shutdown.** The sanitizer run missed a shutdown message. The failure did not name the individual scenario. All 12 transport scenarios passed separately. The original review then passed 34 cases per K1 build and the 39 extra outline comparisons passed.

The two original failures happened under parallel load. The exact causes remain unconfirmed.

## Limits and rollback

- **Scope.** Alt-F and session restoration are outside this batch. [Ten of 13 bundled workflows](inventory.json) have working examples. Agent, Git and neotree still fail to load. [Diagnostics](diagnostics.json) and terminal checks are separate. The register has 151 partial and 107 open entries. The existing wrapped-center indentation difference remains.
- **Rollback.** Omit either visibility grant to disable Ctrl-E. F6 with both grants clears both preferences. G.29 understands the saved flags and command markers. Restore both binaries from `phase-9.5-g-29` together, keep private state and do not switch versions during a write.
