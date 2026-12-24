# Phase 9.5G.31 · Restore one seeded Project Search row

**Proceed with this proof. Keep compatibility open.** The unchanged [session plugin](../../reference/plugins/session_restore.lua) restores one window. The [Project Search listener](../../reference/plugins/project_search.lua#L404) recreates one visible results panel with the editor still focused. The [demo](../../README.md#try-a-restored-search-panel) seeds the data. Its command sets the adapter path explicitly for Python safe-path mode. **A normal export does not save a panel on exit.**

## What changed

[The session owner](../../src/plugins/restore.k1) queues the intent after a successful restore. [K1](../../src/plugins/project-panel-restore.k1) checks the startup owners and their generations, grants, physical root, private state and active clean file before worker delivery and again before display. It derives the label from the current file. The row has no activation target, even with ordinary opening grants. The [worker](../../native/plugins/src/project_panel.lua) accepts one read of `exported_panel` for that listener and checks create and update without focus. It cannot choose a file or send back display text.

The [coverage register](../../migration/phase95/coverage.tsv) advances `editor:panes_restore` from open to partial. `RestoreEditorState`, `GetStorage`, `CreatePanel` and `UpdatePanel` gain a startup example and remain partial. This is targeted delivery to Project Search. Neotree and Agent receive no new capability. The register now has 152 partial and 106 open entries.

| Lines since G.30 | Added | Removed |
| --- | ---: | ---: |
| Production | 283 | 23 |
| K1 tests | 130 | 0 |
| Python comparison, controls and demo | 531 | 0 |
| **Tests and tools** | **661** | **0** |

Counts exclude documentation and evidence. The adapter uses G.3 startup, G.24 panel inspection and the existing worker relay. G.30's inventory was replayed unchanged and [its result](../phase-9.5-g-30/inventory.json) matched byte for byte. Ten of 13 workflows still have working examples. Agent, Git and Neotree remain incomplete.

## Review

Both independent reviewers verified the repair at `187040b`. Invalid panel metadata with an integer above Lua's signed range had blocked otherwise valid document restoration. The opted-in session callback now receives empty panels for unsupported metadata. The host validates the original snapshot. The older numeric limitation outside panel metadata, such as an oversized `saved_at`, remains.

Rust can display stale saved text. K1 intentionally withholds it. A replacement at the same eligible document path with identical bytes can show the same read-only result. Replacing private state, even with identical bytes, cancels publication. The [contract](../../phase95g31/contract.md) documents permissions and seed fields.

## Verification

All 803 inputs matched candidate `9fac855fab092d2e35137961ef62db8f0ef119dd`. Both Rust profiles agreed twice. The comparator rejected eight altered observations. Disabling the guest’s visible-intent branch removed the panel in Rust release. A wide editor character shifted the Python index of the panel. The adapter now locates the row by its physical path. No frozen G.30 files changed.

- [68 frozen comparisons](verified.json) passed with no skips across debug, release, sanitizer and ASan. Each build also passed [22 focused controls](controls.json). Invalid rows never reached the worker. Late input, disk edits, changed ignores and state replacement blocked display.
- Debug, optimized and sanitizer K1 runs passed 108 static and 486 runtime tests each. ASan instrumented 1,308 functions. Each worker passed 74 tests. [Earlier checks](earlier.json) reused the prior suites, including the existing versioned replays. All 180 passed on their first scheduled run. The G.5 wrapped-center comparison still records 12 Rust guides versus 22 K1 guides.
- The profiler needed longer than the normal five-second editor exit wait. With a longer wait, macOS reported zero leaked bytes on restored, dismissed and stale rows. The [timing run](motion.json) measured ordinary cursor p95 of 3.248 ms against a 16 ms ceiling over 320 ordered callbacks at 60 Hz, excluding 20 warmups.

[Run 37](../../migration/phase95/runs/37.md) records the hashes and [reproduction steps](../../migration/README.md#phase-95g31-checks).

## Limits and rollback

Only a preseeded, visible, right-hand 64-cell panel and one active-file row are supported. No automatic capture, general layouts, focus restoration or navigation. Keep seeded state separate. To disable the feature, omit the new grant and use the original empty-panel snapshot. G.30 rejects nonempty panel metadata. Restore the matching G.30 editor and worker together from `phase-9.5-g-30` if reverting.
