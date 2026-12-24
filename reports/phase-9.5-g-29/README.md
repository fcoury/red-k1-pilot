# Phase 9.5G.29 · Include ignored project files with Alt-I

**Proceed with G.29. Keep Phase 9.5 open.** In [Find in Files](../../README.md#search-ignored-project-files), Alt-I includes files excluded by supported ignore rules. Alt-H still controls dotfiles. A hidden file under an ignored directory needs both filters. F6 restores regex and clears the authorized visibility filters.

## Permission and ownership

- **Startup** binds `--grant-project-ignored OWNER/COMMAND` to the same explicit Lua owner and command as the search grant. Neither settings nor stored flags can grant access. A script may see matching lines and paths, including secrets in ignored files. Use a [narrow project root](../../src/cli/README.md#search-ignored-project-files).
- **The picker** [queues the action](../../src/plugins/project-hidden.k1), invalidates old rows and retires exported privileged results. The [worker](../../native/plugins/src/project_search.lua) invokes the original [Lua handler](../../reference/plugins/project_search.lua#L248) and checks the proposed operation, flags, badges and search. [K1](../../src/plugins/project-toggle.k1) verifies the current request and merges only confirmed fields. Omitting a permission masks the saved value. A cancelled pending action cannot change preferences.
- **The scanner** [skips reading ignore rules](../../src/platform/walk.c) only on an authorized request to include ignored files. Metadata, links, private paths, identities, file sizes and content checks still apply. [Picker opening](../../src/plugins/project-open.k1) and [panel activation](../../src/plugins/project-panel-open.k1) revalidate the target under the same policy. No other scanner gains this opt-in.

## Comparison and privacy

The first [public trace](../../phase95g29/visible.jsonl) at `4bfac3d` used `cobalt` as a recalled query. With ignore rules disabled, Rust found three source lines plus the query in its own temporary `red/preferences.json`. K1 excluded the private file. The [independent privacy check](../../phase95g29/review_ignored.py) retains that original difference and checks both counts. It permits either file to arrive first in Rust's parallel scan.

For an ordered single-file comparison, [version 2](../../phase95g29/contract.md) uses `^Cobalt`. The other 23 public observations were identical. The coordinator regenerated the baseline twice in both Rust profiles with a new reserved cohort. Both versions rejected 24 altered observations and a guest that left ignored search off. K1 never ran against the first reserved cohort. Two additional fixtures also needed scoped queries. An unqualified regex alternative matched incidental text, and the original additional history case matched its own saved value. Both now use patterns unique to the target.

## Review and repairs

Two independent reviewers challenged draft `7c42c2e`, cross-checked the findings and accepted repair `0155fc1`.

| Finding | Repair and evidence |
| --- | --- |
| In a full, short picker, panel actions overwrote Alt-H, Alt-I and F6. | [The renderer](../../src/ui/dialog.k1) places compact shortcuts in the footer when they fit. The behavior reviewer checked 33 combinations of grants and terminal sizes. |
| At 48 columns the three badges cut off the 500-match limit warning. | Reserve the full warning, then fit whole badges in order. The behavior reviewer compared 14 settled frames with [Rust](../../reference/src/ui/picker.rs#L1973). The live regression crosses the badge thresholds and returns to 80 columns. |
| The host checked the two visibility flags alongside the original file stamp. The stamp omitted the flags. Neither reviewer demonstrated an unauthorized open. | Include the two flags in privileged stamps. [A native probe](../../phase95g29/scan_ignored.c) tried every scan and reopen combination on a plain readable file. Only the four matching pairs opened. Ordinary stamps stay unchanged. |

The first resize probes sometimes sampled an old frame. The current checks wait for the expected full status, badge set and shortcut text. In the original privacy control, Rust could select the preferences row first. The test now counts all three source rows independently of that selection. The ordered version 2 comparisons remain exact.

## Verification

Before scoring, all 779 files matched Git candidate `a6f2f73174767fa330d391abd2326130c3906ff0`. [Run 35](../../migration/phase95/runs/35.md) records hashes and [reproduction commands](../../migration/README.md#phase-95g29-checks). No G.29 cases were skipped.

| Check | Result |
| --- | --- |
| [Frozen journeys](verified.json) | 24 public and 16 reserved cases per debug, release, sanitizer and ASan build. All 160 passed. |
| [Additional comparisons](regressions.json) | 32 per Rust profile and K1 build, including Unicode columns, nested paths, literal matching and recall. |
| [Review](review.json) | 23 controls per Rust profile and 77 checks per K1 build. Includes independent permissions, private files, changed targets, late ignore rules, panels and restarts. |
| [Live picker](live.json) | 80 checks per build and again with the installed pair. Includes pending turns, forged replies, cancellation, storage conflicts and keyboard encodings. |
| [Protocol](channel.json) | Both worker profiles rejected 57 invalid exchanges each and checked the original guest's filter proposals and selections. |
| [Terminal](terminal.json) | 13 cases per build, including combined filters, opening, reset and interrupted searches. |
| [Health](health.json) | CLI, configuration, file and terminal safety checks on each build. Clean offline build passed. |
| [Earlier suites](earlier.json) | Pinned baseline twice per Rust profile, history, keyboard, rendering, language services and plugin batches through G.28. |
| [Timing](motion.json) | Cursor p95 0.346 ms, query echo p95 0.201 ms, initial search 105.8 ms including debounce. Alt-I to three matches p95 11.065 ms, F6 to zero p95 7.018 ms. |

The 16 ms ceiling applies to ordinary motion. The harness ran 320 ordered cursor callbacks and 120 query edits at 60 Hz. Each excludes 20 warmups. Filter samples exclude the first five of 25 cycles. The [CPU samples](cpu.json) show 46% and 50% idle before the run and 19–50% idle during it.

Debug, release and sanitizer each passed 102 static and 475 runtime K1 tests. ASan instrumented 1,296 functions. The two worker profiles passed 74 tests each. The [native checks](../../phase95g29/port_ignored.py) passed in debug, optimized and address plus undefined behavior sanitizer builds. [macOS leaks](leaks.py) reported zero leaked bytes after six search, reset and reload cycles. Terminal settings were restored.

## Earlier suite retries

The coordinator discarded preliminary builds after the file stamp repair changed their inputs, then rebuilt and repeated the dependent checks. Of 169 earlier checks, 156 passed on their first scheduled run. Five needed investigation. The eight remaining checks in those groups ran separately. All have passing results, including the isolated G.20 replay. The original G.19 configuration adapter remains in use.

- **G.5 wrapped movement.** The sanitizer build showed 49:1 after 50 down commands. A focused probe observed 49:1 at 159 ms and 51:1 at 221 ms. The unmodified verification script passed on repeat. The wrapped-center control retained the separate 12 versus 22 guide difference.
- **G.14 click after resizing.** Release stayed at 4:13 on the first run. Five focused repeats across all four modes passed. All 93 cases and both following scripts passed unchanged. The missed click did not recur and its exact cause is unknown.
- **G.15 pane switch.** The two Rust profiles sampled different first rows in `vsplit-hidden-b`. One frame showed the first source line where the other showed the breadcrumb. Focused probes reached the expected breadcrumb, and the unmodified 46-case review and 37 additional comparisons passed.
- **G.20 repeat split.** The old test failed in Rust debug, then release. Two of six additional Rust trials selected the temporary `red/preferences.json` before `blue.txt`. The original parser accepts only text-file selections. The [isolated replay](isolated_split.py) excludes only the temporary home directory from that one fixture. All 19 original comparisons, including the eight frames, undo and exact two-query history in that case, then matched in both Rust profiles and all four K1 builds. The 32 additional split comparisons also passed. The original G.20 script and its expectations are unchanged.
- **G.7 symbol picker.** The trailing-empty-line probe saw the picker before it could find the expected row. The failure did not identify the profile. Each of the six programs displayed 2:1 and landed at 1:1 in a separate run. The original suite then passed unchanged.

## Limits and rollback

- **Scope.** Ctrl-E, Alt-F and session restoration of filters remain outside this batch. The native reader supports a subset of Git rules. K1 still conservatively excludes case variants of `.git` and `.bare`. Multi-file ordering can differ from Rust's parallel walker.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) have working examples. Agent, Git and neotree still fail to load. [Diagnostics](diagnostics.json) are separate from real terminal behavior. The coverage register has 151 partial and 107 open entries. The inherited wrapped-center indentation difference remains at 12 Rust guides versus 22 K1 guides.
- **Rollback.** Omit the ignored grant to mask access. If persisting state, press F6 with the grant enabled before downgrading, or keep the old state file separate. G.28 rejects a saved true ignored flag. Restore both binaries from `phase-9.5-g-28` together. Avoid switching versions during a state write.
