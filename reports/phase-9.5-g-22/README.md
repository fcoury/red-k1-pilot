# Phase 9.5G.22 · Toggle regex and literal matching

**Press Alt-R in Find in Files to switch modes.** The [demo](../../README.md#switch-between-regex-and-literal-search) uses a disposable Rust project. Search for `sky.stroke`. Regex mode finds the two calls and `sky_stroke`. Literal mode shows the two calls and a `literal` badge.

## Permission and ownership

- [Startup](../../src/main.k1) requires the same explicit Lua command for `--grant-project-toggle` and `--grant-project-search`. Neither grants file opening or splitting. Without the toggle permission the command uses regex and preserves any stored literal preference.
- The [decoder](../../src/cli/input.k1) recognizes Escape followed by lowercase `r` and CSI-u `114;3u` in the authorized picker. A flip keeps the query and draft history. It immediately retires the old selection and scanner.
- The [K1 picker](../../src/plugins/project-picker.k1) separates the requested, sent and acknowledged modes. The [worker](../../native/plugins/src/project_search.lua) invokes [Red’s Lua action](../../reference/plugins/project_search.lua#L242), checks its exact binding, proposed flags, badges and immediate request. The [reply checks](../../src/plugins/project-toggle.k1) require the original handle, sequence, query, mode, preview, status and next request ID. A displaced request consumes its ID without publishing stale results.
- Normal edits and history recall keep their 100 ms debounce. Alt-R refreshes a nonempty query immediately. An empty query only switches the mode. The [text bridge](../../native/search.rs) uses [Red’s fixed-string option](../../reference/crates/red-workspace-search/src/lib.rs#L101) with the same smart-case rules and byte offsets. K1 still owns scanning, visibility, rows and validated navigation.
- Only the host commits the filter setting. The record has one mutable boolean, `regex`. The three flags for hidden files, ignored paths and link following must be false. The mode belongs to the plugin owner and persists only with `--plugin-state`. Reusing that state file shares the mode across roots. Query history remains per root. A confirmed change survives dismissal. Cancelling an outstanding toggle leaves the saved mode alone.

## Review and repairs

G.21 was already checkpointed at `20f0183`. Debug and release Red at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` agreed twice on 24 public and 16 reserved journeys. The [baseline](../../phase95g22/baseline.json) at `28a95a1` rejected 23 altered observations and a modified callback that always used regex. Two independent readers challenged draft `897516d` and reproduced each other’s findings. One repair round preceded final scoring.

| Finding | Reproduction | Resolution |
| --- | --- | --- |
| Renamed private state | Move the loaded state file into the searchable tree and put an identical copy at the original path. An Alt-R save replaced the scanner’s exclusion identity, exposing the moved file even with preview-only permission. | [Private writes](../../src/platform/host.c) compare the loaded device and inode as well as the expected bytes. The storage owner replaces its exclusion only on success. Verified through preview, Enter, split-enabled search and the existing history writer. |
| Failed save retired a healthy worker | Remove write permission in a temporary project, toggle and restore permission. The draft preserved bytes but the next search was unknown and reload failed. | Cancel the suspended picker with its original handle, report the write failure and allow the next command to reload the prior mode. Invalid protocol and lost workers still fail closed. |
| PageDown chose the wrong row | With nine identical matches at 80×24 and no split grant, the draft displayed seven rows and opened line 8. Rust displayed six rows and opened line 7. | [Reserve the action row](../../src/plugins/dialog-layout.k1) before dividing the preview area when toggling is enabled. Check both modes, repeated flips and a wide layout. |
| Inherited BOM failure | For a UTF-8 BOM followed by `yfoo.bar`, Rust’s byte conversion can exit with status 101 on Enter. | K1 refuses the non-boundary offset and preserves the buffer and history. Kept this safety check separate from matched totals. |

The [review cases](../../phase95g22/review_literal.py) also check the original’s distinct forbidden-LF message, malformed saved flags, visibility, state capacity and restarting the editor. The previous history-preservation test now seeds a full valid filter object and checks all four fields. Separate cases reject malformed values. The old comparison contracts and protected expectations remain unchanged.

## Verification

Candidate `626eb0202fe3922f09e9bd7bc31290937923f5bf` was frozen before reserved scoring. See [run 28](../../migration/phase95/runs/28.md), [contract](../../phase95g22/contract.md), [protocol](../../phase95g22/abi.md) and [commands](../../migration/README.md#phase-95g22-checks).

| Evidence | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | All 652 input hashes matched Git. Each native build passed 24 public and 16 reserved journeys. All 160 passed with zero failures and skips. |
| [Additional comparisons](regressions.json) | 32 per Rust profile and K1 build. Includes punctuation, byte offsets, smart case, replacement, recall and splits. |
| [Review checks](review.json) | 12 controls per Rust profile and 46 per K1 build, including private state, failed saves, visibility and paging. |
| [Live checks](live.json) | 76 per K1 build and again on the installed pair. Includes forged modes and descriptors, premature Enter, interrupted flips, input bursts and stale results. |
| [Worker](channel.json) | Both profiles accepted immediate mode refresh, restored preferences, cancellation and three navigation paths. Each rejected 36 invalid exchanges. |
| [Terminal](terminal.json) | Six per build, including invalid regex recovery, both splits, switching back and signals during idle and busy search. |
| [Health](health.json) | 19 CLI checks, 11 file and configuration guards and eight direct terminal checks per build. A separate clean offline build passed. |
| [Earlier suites](earlier.json) | Original Rust baseline, history, keyboard, rendering, files, language services and plugin work through G.21. |
| [Timing](motion.json) | Cursor p95 3.730 ms. Query echo p95 0.214 ms. Alt-R to settled results took 5.731 ms entering literal mode and 5.606 ms returning to regex at p95. Initial search settled in 113.0 ms including its 100 ms delay. |

The 16 ms gate applies to ordinary cursor movement. The cursor and query tests ran at 60 Hz with 320 callbacks and 120 edits respectively, excluding 20 warmups from each. Mode timing used 25 switches in each direction and excluded the first five. The [CPU samples](cpu.json) showed 43% and 59% idle before measurement and 0–69% idle during the run.

Debug, release and sanitized builds passed 85 static and 406 runtime K1 tests each. Clang ASan instrumented 1,226 K1 functions and the native port. Both worker profiles passed 69 tests and both text bridge profiles passed six. The [macOS leak check](leaks.py) restored terminal settings and reported zero leaked bytes across six search, toggle, split and reload cycles.

## Earlier suite retries

In the G.5 `wrapped-jump` comparison, Rust debug showed the cursor at 1:1 and release at 51:1 on the first movement. Running one independent terminal at a time gave matching Rust observations and passed all 19 additional comparisons in every K1 build. The 24 viewport probes and nine event checks then passed in every build. The separate wrapped-center probe still records the known 12 guides in Rust and 22 in K1. The original terminal expectations and timeouts stayed unchanged.

## Limits and rollback

- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) run in their tested scope. Agent, Git and neotree remain blocked. Both original profiles passed 39 shipped tests. [Ungranted diagnostics](diagnostics.json) remain separate. The 258-entry register has 146 partial and 112 open entries. The G.5 wrapped-center guide difference remains.
- **Scope.** The mode switch cannot enable hidden files, ignored paths or link traversal. General badge updates, hiding previews, exporting results and restoring panels remain outside this batch. The [scanner limits](../phase-9.5-g-18/README.md#limits-and-rollback) and two-pane limit still apply.
- **Privacy.** Use trusted scripts. The optional worker is a separate process without an OS sandbox. The 512 KiB private state limit includes preferences and history. If the private file has been replaced, restart to load its new identity. Never move sensitive state into a project that other tools can search.
- **Rollback.** Remove the toggle grant to use regex only. Keep a private backup of state before downgrading. G.21 does not support literal preferences. Switch back to regex in G.22 before restoring the saved pair or rebuilding both binaries from `phase-9.5-g-21`.
