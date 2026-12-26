# Phase 9.5G.34 · Read-only Git status (fixture only)

**G.34 is fixture-only. Ordinary repositories remain unsupported.** I applied the disposable test restriction to the launcher itself. It requires a private root under `/private/tmp` and rejects `.git/config`, which even `git init` creates. These safeguards remain frozen. Leave your own repository and configuration intact.

The [demo](../../README.md#git-status-demo-fixture-only) creates staged, unstaged and untracked changes in a private repository. Enter `:GitDashboard`, move with `j` or `k`, then close with `q`. Reopen to refresh. The editor, its files and the repository remain unchanged during inspection.

## What runs

- [The grant](../../src/plugins/registry.k1) selects one ordinary startup Lua command. The [job owner](../../src/plugins/services.k1) validates [the exact request](../../src/plugins/git-status.k1) and retains the process for that generation and command.
- [The native launcher](../../src/platform/jobs.c) pins both directories at startup. A fixed system Git invocation runs with optional locks, external configuration, hooks, prompts, transport and lazy fetching disabled. The guest supplies no executable path or arguments to the OS. K1 delivers a single bounded NUL-delimited result only after both pipes drain and Git exits successfully.
- [The shipped Lua parser](../../reference/plugins/git/status.lua) classifies paths. The [dashboard](../../reference/plugins/git/dashboard.lua) chooses labels and sections. The [worker](../../native/plugins/src/history.lua) projects the list into G.33's [workspace](../../src/plugins/workspace-view.k1). Movement is local. Only close returns to the guest. No background polling, diff, statistics, repository operations or write actions.

## Verification and review

- The [Rust fixture](../../reference/src/editor/plugin_fixture.rs) received actual local Git output through controlled process events. Both Rust builds agreed twice. It supports dialog keys only. Initial selection was compared with Rust, while movement and close were exercised in the K1 terminal. The stricter reader rejected 12 injected faults and detected a guest with wrong status labels. Its nine public results matched the [original trace](../../phase95g34/visible.jsonl) byte for byte. Only the fresh second cohort was scored.
- All 814 inputs matched `0ff792b6d0299d15bb70b2584ceb928980fd4ab6`. All [60 comparisons](verified.json) and [ten controls per build](controls.json) passed in debug, release, sanitizer and ASan. No G.34 skips. Debug, optimized and sanitizer each passed 115 static and 499 runtime tests. ASan instrumented 1,350 functions. Each worker profile passed 76 tests. The 30-case protected suite passed twice per Rust profile.
- The ownership reviewer made a sibling file affect status through a linked exclude file and replaced the repository at its granted path. Both reviewers confirmed the repairs reject replacement of either directory, linked metadata and ordinary configuration. A 280,574-byte result failed safely. File hashes and modification times stayed unchanged during status checks.
- The behavior reviewer found an unreachable limit notice with 501 files and a reader that ignored errors. Both reviewers reproduced those findings and a regression affecting ungranted commands named GitDashboard. The corrected view shows the notice below the last selectable file. Unrelated commands work again. The corrected comparison rejects error and loading rows.
- Five release cycles of opening, moving and closing followed by unload left zero bytes leaked in macOS leaks. Terminal flags were restored.
- All [186 earlier scripts](earlier.json) passed, 185 on the first scheduled run. The G.7 disconnect check initially missed the symbol row. In three of 18 diagnostic trials, the title appeared 6.9–7.5 ms before the row. All 18 reached 7:4. This supports a timing explanation without identifying the failed profile. The unchanged full script then passed 55 comparisons per build. The inherited G.5 wrapped-center observation still records 12 Rust guides and 22 K1 guides.
- [CLI and terminal checks](health.json) passed in all four profiles. Both split orientations passed in light and dark themes before and after resize. [Cursor p95](motion.json) was 0.326 ms against the 16 ms ceiling at 60 Hz over 320 ordered callbacks excluding 20 warmups. Picker p95 was 0.178 ms.
- The installed release repeated the public journeys, focused controls and interactive demo. Opening AgentHistory, GitDashboard and AgentHistory again preserved the editor and its undo history. The archived G.33 pair passed the history and undo rehearsal.

## Increment since G.33

| Owner | Added | Removed |
| --- | ---: | ---: |
| Command and dispatch | 119 | 53 |
| Workspace rendering and selection | 41 | 19 |
| K1 job handling | 109 | 7 |
| Native process transport | 111 | 7 |
| Lua and Rust worker | 123 | 57 |
| **Production** | **503** | **143** |
| K1 tests | 90 | 2 |
| Worker tests | 25 | 0 |
| Python checks and demo | 445 | 0 |
| **Tests and tools** | **560** | **2** |

Measured before scoring. Documentation and generated evidence are excluded.

## Scope and rollback

The [existing inventory](../phase-9.5-g-30/inventory.json) still reproduces without the new grants. Together with [AgentHistory](../phase-9.5-g-33/README.md) there are **11 earlier working examples, one Git fixture and one blocked plugin, Neotree**. The Git fixture contributes additional Lua evidence for `SpawnProcess`, `process:<id>`, `OpenWorkspace`, `UpdateWorkspace`, `CloseWorkspace` and `workspace:event:<id>`. These rows remain partial. The fixture does not exercise `workspace.git_status`, generic process authority or Husk workspace support.

Use only [private disposable fixtures](../../src/cli/README.md#read-only-git-status) under your control. Do not use live repositories or run competing writers. The launcher checks metadata before spawn. It does not sandbox a concurrent same-user writer. Failed reads can retire the plugin until restart. The list is limited to 500 changes and 256 KiB of raw status output.

Omit the grant and Git script to disable the feature. To roll back use the G.33 editor and worker together from `phase-9.5-g-33`. No state conversion is required. See the [run log](../../migration/phase95/runs/40.md) and [reproduction commands](../../migration/README.md#phase-95g34-checks).
