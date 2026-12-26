# Phase 9.5G.35 · Read-only directory panels

**The unchanged [NeoTree command](../../reference/plugins/neotree/panel.lua) now lists the immediate children of ordinary workspace roots.** [Open the tree](../../README.md#inspect-a-directory-with-neotree) with the existing file grant. Move with `j` or `k`, close with `q` and reopen to see changes. An independent Lua command named Browse used the same contract with a different panel ID and width.

## What the host owns

- [Registration](../../src/plugins/registry.k1) matches a single file grant to a direct startup Lua command and panel listener. The command can request one root listing. The [scanner](../../src/platform/walk.c) checks the root identity before reading. The [shared query](../../src/plugins/file-queries.k1) excludes protected files and holds the sorted entries until acknowledgement.
- The [worker](../../native/plugins/src/tree.lua) compares the returned model with the original ordered names, paths and kinds. The [host](../../src/plugins/directory-tree.k1) checks the panel ID, width, count and truncation flag before it copies its own labels into the dialog. Selection stays local. No editor path or text crosses to the tree.
- The [grid](../../src/ui/workspace.k1) makes room for the panel in the current frame. It clips the right side of the document while the panel is open. Closing restores the same editor view. An active file directly in the listing is selected. Other files leave the root selected.

## Review and verification

- The behavior reviewer found that `Émile.txt` preceded `éclair.txt` in K1. The [Unicode bridge](../../native/unicode.rs) now lowercases the whole name as Red does. This also changes ordinary directory results for some non-ASCII names. An ordinary command confirmed both Rust profiles and all four K1 builds agree. The pinned K1 compiler defines `size` as signed, so the negative foreign error sentinel is valid.
- The ownership reviewer reordered a guest array without changing its identity. The draft still displayed the host order. The corrected worker rejects that model. Both reviewers confirmed the fixes and rechecked literal markers and dividers. The [revised comparison](../../phase95g35/tree.py) preserves the previous seven records and adds two targeted cases.
- Both Rust builds agreed twice. The comparator rejected eight faults and detected a guest dropping entries. All 818 inputs matched candidate `f7cb991dcf678c3cdfc67b32444973f7b56532de`. The four K1 builds passed [60 comparisons](verified.json) and [seven controls each](controls.json). Only the fresh second reserved cohort was scored. No G.35 skips.
- Debug, optimized and sanitizer builds each passed 116 static and 501 runtime tests. ASan covered 1,356 functions. Both workers passed 77 tests and each Unicode build passed seven. The protected 30-case suite passed twice per profile. The release restored terminal flags and macOS reported zero leaked bytes after six tree cycles, a changed listing and unload.
- [Terminal and CLI checks](health.json) passed in all four profiles. Both split orientations passed in dark and light themes before and after resize. [Cursor p95](motion.json) was 0.419 ms against the 16 ms ceiling at 60 Hz, with 320 ordered callbacks excluding 20 warmups. Picker p95 was 0.196 ms.
- The installed release repeated the public cases, seven controls, the documented relative command and a combined tree, AgentHistory and undo journey. The G.34 rollback pair passed history and undo. A directory with 4,097 files showed a limited snapshot on two openings.

### Earlier suites

All [188 scripts](earlier.json) passed unchanged. The first schedule passed 179, failed six and deferred three dependent scripts. Some runs coincided with 1–2% CPU idle. The original failures remain recorded because isolated passes alone cannot establish their cause.

- **G.16.** The initial release review and subsequent sanitizer and debug runs missed a shutdown. A diagnostic run identified immediate quit in the sanitizer profile. Its trace contained initialize and exit. A delayed server reproduced missing shutdown on G.34 and G.35. The [existing 100 ms grace period](../../src/language/notifications.k1#L44) can expire before initialization. The original failure profiles did not identify their scenario. All 12 isolated lifecycle cases passed on three binaries, as did another 27 immediate quits. The unchanged full review and 39 extra comparisons passed.
- **G.15, G.4 and G.5.** Rust builds differed on a split breadcrumb, restart mode and wrapped jump. A focused run saw the breadcrumb appear after 372 ms. Both profiles repeated the expected Normal mode and position 51:1. The separate inherited G.5 observation remains 12 Rust guides versus 22 K1 guides.
- **G.2 and G.8.** A sanitizer insertion burst showed 2:4 instead of 2:5. All six programs then showed 2:5 followed by 2:6. A debug picker failed while fetching a large outline. Both the 4,096 and 4,097 cases passed separately against both Rust profiles, and the unmodified terminal suite passed on replay.

## Increment since G.34

| Owner | Added | Removed |
| --- | ---: | ---: |
| Commands and registration | 66 | 20 |
| Directory query and projection | 94 | 11 |
| Native root scan | 42 | 10 |
| Workspace selection and grid | 35 | 2 |
| Unicode bridge | 30 | 0 |
| Lua and Rust worker | 152 | 8 |
| **Production** | **419** | **51** |
| K1 tests | 78 | 0 |
| Worker and Unicode tests | 40 | 0 |
| Python checks | 380 | 0 |
| **Tests and tools** | **498** | **0** |

Measured before scoring. Excludes documentation and generated evidence.

## Limits and rollback

This is a read-only snapshot. K1 filters hidden and ignored names, links, unsafe labels and protected state. The Rust tree can display additional names and expand a nested active path. Escape in K1 closes the modal, while Rust can leave the tree visible and unfocused. The view supports neither file actions nor expansion. Git status and watches are unavailable. Reopen for fresh data. A failed request can retire the command until restart.

The [coverage register](../../migration/phase95/coverage.tsv) adds partial evidence for the tree helper, its UpdateTreePanel host operation and FocusEditor. The direct arbitrary tree API and general panel updates remain unverified. The existing directory query, panel lifecycle and close event gain additional evidence. This is Lua-only. The [Git trial](../phase-9.5-g-34/README.md) remains fixture-only.

Omit the file grant and plugin to disable the view. Restore the editor and worker together from `phase-9.5-g-34` to roll back. No saved data changes are needed. See [commands](../../migration/README.md#phase-95g35-checks) and [run 41](../../migration/phase95/runs/41.md).
