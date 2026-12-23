# Phase 9.5G.23 · Show and hide Find in Files previews

**Alt-P and F4 toggle the selected-line preview.** The [demo](../../README.md#show-or-hide-a-search-preview) searches 18 lines. At 80×24, hiding the preview expands the list from six results to thirteen. Ctrl-F then moves from the first to the fourteenth match. F4 brings back the preview of that same match.

## Permission and ownership

1. **Use the registered action.** [Rust checks custom actions](../../reference/src/ui/picker.rs#L3839) before its built-in preview shortcut. Disabling the original [Lua action](../../reference/plugins/project_search.lua#L266) stopped both keys in the reference terminal. The existing project search grant is sufficient. An optional [worker binding](../../native/plugins/src/project_search.lua) confirms both aliases and the action label. A legacy picker without the binding keeps its earlier behavior.
2. **Keep the selection.** The [dispatcher](../../src/main.k1) changes visibility and recomputes [list bounds](../../src/plugins/dialog-layout.k1) around the marked result. The [preview](../../src/plugins/picker-locations.k1) borrows the selected line already held by the query. It does not read the path again.
3. **Keep the current scan.** Each [preview request](../../src/plugins/project-preview.k1) has its own counter. It records index, count, status and the phase to resume. The [worker](../../native/plugins/src/project_search.lua) invokes Lua with a private copy of the marked item and checks the response. K1 validates the query, request and callback identities, visibility and displayed counts. A toggle cannot start a search, grant navigation, change a matching mode or write storage.
4. **Handle late results.** [K1](../../src/plugins/project-picker.k1) retains the visibility requested when each scan started. Its first hit and completed response use that value. Lua can rebuild those rows under the latest visibility. A later edit discards old rows and the scanner without invalidating the pending acknowledgment. A selection during preview waits for validation, including any pending reversal. Escape or Ctrl-C suppresses a pending open.

## Review and repairs

G.22 was already checkpointed at `63192ba`. Debug and release Red at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on the 24 public and original 16 reserved journeys. The [baseline](../../phase95g23/baseline.json) at `c5e9b10` detected 23 altered observations and a guest that ignored preview changes.

Two independent readers challenged draft `c7124cc` and checked each other’s findings. The first repair fixed the behavior and callback checks below. The second restored compatibility for a legacy callback.

| Finding | Reproduction | Resolution |
| --- | --- | --- |
| Wrong row with Ctrl-F or Ctrl-B | At 80×24 press Alt-P, Ctrl-F, Enter on a long list. Rust opened match 14. The draft opened match 1. | With a hidden preview both keys page through the visible list. With the preview enabled the selection stays put. |
| Extra line in a ten-row window | A 48×10 terminal showed a preview line where Rust had room only for the result and divider. | Suppress painting without changing the requested visibility. Resizing to 48×11 or 100×10 restores the preview automatically. |
| Malformed bindings and missing badges | The draft silently discarded an extra action field and accepted a missing badge refresh without an Alt-R grant. | Check the complete binding before projection. Require a badge refresh on the registered preview path. |
| Sparse callback | A Lua table with a missing first row could report length four while `ipairs` checked zero items. A foreign key also escaped validation. | Check every host index with raw access and require exactly those keys for the preview action. K1 retained the real result data throughout. |
| Legacy metadata | The unchanged G.20 channel test attaches metadata at index zero and mutates the guest’s copy of a row. An overstrict key check rejected the whole legacy update. | Preserve the old sequence behavior while validating every one-based row. Index zero can never select a target. Test both protocols independently. |

Candidate `36f2333` matched its initial comparison but failed the earlier compatibility test. I stopped that replay, retained the initial lock and generated [16 fresh reserved projects](../../phase95g23/baseline-v2.json). Both Rust profiles agreed twice on the new projects. The [second cohort](../../phase95g23/cohort_v2.py) binds the new commitments to the unchanged original baseline, public traces and comparator. Only the final candidate counts below.

## Verification

Final candidate `361cc518bf9bcf8a9976bc596bb6b1e0ee5493c7` was frozen before scoring the new cohort. See [run 29](../../migration/phase95/runs/29.md), the [contract](../../phase95g23/contract.md), [protocol](../../phase95g23/abi.md) and [commands](../../migration/README.md#phase-95g23-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | All 671 input hashes matched Git. Each build passed 24 public and 16 fresh reserved journeys. All 160 passed with zero failures and skips. |
| [Additional comparisons](regressions.json) | 32 per Rust profile and K1 build, including page boundaries, wide layouts, query replacement, history and splits. |
| [Review checks](review.json) | 16 Rust controls per profile and 38 per K1 build, including rapid selection, resizing, malformed guests and stale targets. |
| [Live checks](live.json) | 83 per build and again on the installed pair. Includes held turns, first and final results, cancellation, role restrictions, stale files and rapid reversals. |
| [Worker](channel.json) | Both profiles accepted preview changes before and during a scan, regex mode changes and all three opening paths. Each rejected 45 invalid exchanges. |
| [Terminal](terminal.json) | Six checks per build, including F4, restoration, horizontal and vertical splits and signals during idle and busy searches. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards and eight direct terminal checks per build. A separate clean offline build passed. |
| [Earlier suites](earlier.json) | Original Rust baseline, history, keyboard, rendering, files, language services and plugin batches through G.22. |
| [Timing](motion.json) | Cursor p95 0.425 ms. Query echo p95 0.192 ms. Alt-P to expanded results took 0.516 ms and F4 to a restored preview took 0.389 ms at p95. The initial search settled in 112.7 ms including its 100 ms delay. |

The 16 ms gate applies to ordinary cursor movement. The cursor and typing tests ran at 60 Hz with 320 callbacks and 120 edits respectively, excluding 20 warmups from each. The preview test checked both visible rows and selected text in one frame over 25 switches each way, excluding five warmups per direction. The [CPU samples](cpu.json) showed 31% and 28% idle before measurement and 16–52% idle during the run.

Debug, release and sanitized builds each passed 86 static and 415 runtime K1 tests. Clang ASan instrumented 1,236 K1 functions and the native port. Both worker profiles passed 70 tests and both text bridge profiles passed six. The [macOS leak check](leaks.py) restored terminal settings and reported zero leaked bytes after six preview, split and reload cycles.

## Earlier suite retries

I restarted the cumulative replay for the final worker after the G.20 compatibility repair. The original G.20 channel suite passed without edits. In G.7 the superseded run missed a row while exercising disconnect handling. The final run initially captured a partial symbol row without a position in the original Rust editor. The unchanged rerun passed all 55 additional terminal comparisons per build, including its separate error and connection checks. In G.15 the two original Rust profiles differed by one line of scroll on the initial split before resizing. Six isolated repeats agreed on the first visible line. The unchanged rerun passed all 37 additional split comparisons per profile. All earlier expected results and timeouts stayed unchanged. The separate G.5 wrapped-center probe records the known 12 guides in Rust and 22 in K1.

## Limits and rollback

- **Presentation.** The K1 pilot displays the selected saved line. Rust also shows surrounding lines and can place them beside the results. With the preview enabled, Ctrl-F and Ctrl-B leave the selection in place. The one-line K1 preview has no additional text to scroll. Hiding it does not remove data already shared with the trusted plugin.
- **Scope.** Visibility resets on every new picker. History, literal matching and splits retain their earlier grants. Export, panel restoration, hidden and ignored paths and link following remain separate work. The worker is a separate process without an OS sandbox.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) work within their tested scope. Agent, Git and neotree remain blocked. Each Rust profile passed 39 shipped tests. [Ungranted diagnostics](diagnostics.json) remain separate. The register has 146 partial and 112 open entries. The inherited G.5 wrapped-center guide difference remains.
- **Rollback.** Restore the saved G.22 editor and worker together or rebuild both at `phase-9.5-g-22`. Preview visibility has no stored setting and needs no state migration.
