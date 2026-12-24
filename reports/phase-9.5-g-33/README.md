# Phase 9.5G.33 · Inspect local edit history

**Read-only AgentHistory works with the unchanged shipped plugin.** [Make two real edits](../../README.md#inspect-edit-history), select either one to see its changes, filter by author and return to the file. No provider or account is involved. See [access and limits](../../src/cli/README.md#read-only-edit-history).

## Ownership

- **Command.** One `--grant-history agent/AgentHistory` gives the trusted startup script access to recent changes in named open files, including unsaved and removed text. The [worker](../../native/plugins/src/history.lua) registers just this command. Its private listener handles workspace selection, filtering and close. Other callbacks remain inactive.
- **Data.** [The existing history query](../../src/plugins/history.k1) retains its original schema for other callers. The reader adds [bounded previews](../../src/plugins/history-preview.k1) from the recorded replacements, their original line positions and commit time. The editor stores no duplicate history or additional copies of replacement text.
- **View.** [The Lua guest](../../reference/plugins/agent/history.lua) chooses the rows, filter, selected document and labels. The [modal](../../src/plugins/workspace-view.k1) holds the prior row and detail together until a matching update arrives. The [renderer](../../src/ui/workspace.k1) uses the grid for stacked and side-by-side layouts. The host consumes `r` and omits the unsupported action and its empty-state instructions.

## Review and corrections

- **Focus.** The ownership reviewer found that `qx` deleted a character and retired the worker. The behavior reviewer reproduced it. Both found that typing `a` on submission could enter Insert mode. K1 now keeps typeahead in the modal from submission through the empty close acknowledgement. Red can apply opening keys to the editor. K1 deliberately reserves them for the view.
- **Selection.** In Red, selecting the second edit and pressing `a` twice could leave the first row marked while showing the second diff. K1 uses the guest's chosen detail to keep the matching row selected.
- **History size and identity.** The behavior reviewer found that 65 deletions hid the oldest row and two files named `ink.txt` counted as one. The ownership reviewer confirmed both. The repaired command showed 500 small edits and used a buffer number for external files. Both reviewers rechecked the fixes. A 256 KiB response budget can still shorten the list. Detail is clipped to the visible area.
- **Comparison.** Version 1 missed blank additions and treated the word `revert` in document text as a hint. [Version 2](../../phase95g33/contract.md) records line numbers and tests literal hunk text. All seven earlier journeys agreed after excluding the new line numbers. The first reserved cohort was never scored.
- **Protected inputs.** Restored the original Phase 3 coordinate source. Phase 5 and 6 checked the [new transaction metadata](../../phase95g33/history.json) against the existing version chain. The original comparison inputs and expected behavior remain unchanged.

## Verification

- All 814 inputs matched candidate `ee5bcdbdd40522af095787e5655c2fe0bd9336bb`. Both original profiles matched twice. The comparator rejected eight faults and detected an altered guest attribution. The [four K1 profiles](verified.json) passed all 60 comparisons, including six reserved cases each. The [focused checks](controls.json) cover 65 edits across same-named files, blocked grants, a forged revert and real worker traffic. No G.33 skips.
- Debug, optimized and sanitizer builds passed 113 static and 494 runtime tests each. ASan covered 1,348 functions. Both worker profiles passed 75 tests. The protected 30-case reference suite passed twice per profile. The release editor restored terminal flags and macOS reported zero leaked bytes after five history cycles and unload.
- All [184 earlier scripts](earlier.json) passed on their first scheduled run. The [CLI and terminal checks](health.json), public journeys and focused controls passed on the installed release or its identical verified build. The installed demo displayed both edits, filtered and returned to the unchanged editor. Both split orientations passed in dark and light themes before and after resize. The inherited G.5 wrapped-center comparison still records 12 guides in Rust and 22 in K1.
- [Ordinary cursor p95](motion.json) was 0.340 ms against the 16 ms ceiling over 320 ordered callbacks at 60 Hz, excluding 20 warmups. Picker p95 was 0.320 ms. CPU idle ranged from 66% to 84%.

## Size before freeze

| Owner | Added | Removed |
| --- | ---: | ---: |
| Command, grants and dispatch | 161 | 15 |
| Workspace model, input and rendering | 145 | 4 |
| History and transaction metadata | 108 | 3 |
| Lua and Rust worker | 124 | 7 |
| **Production** | **538** | **29** |
| K1 tests | 89 | 0 |
| Worker tests | 37 | 0 |
| Python checks and demo | 369 | 1 |
| **Tests and tools** | **495** | **1** |

Compared with G.32. Documentation and generated evidence are excluded.

## Compatibility and rollback

The unchanged [G.30 inventory](../phase-9.5-g-30/inventory.json) still applies without the grant. With the new command, **11 of 13** shipped plugins have a working example. Git and Neotree remain blocked. The [register](../../migration/phase95/coverage.tsv) advances EditHistory and records partial OpenWorkspace, UpdateWorkspace, CloseWorkspace and workspace events. RevertTransaction remains open. Full compatibility and cutover remain unverified.

Omit the grant and Agent script to disable this workflow. Use the editor and worker together from `phase-9.5-g-32` to roll back. The archived pair passed a disposable edit, undo and exit. No state conversion is needed. See the [run log](../../migration/phase95/runs/39.md) and [commands](../../migration/README.md#phase-95g33-checks).
