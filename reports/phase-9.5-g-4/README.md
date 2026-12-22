# Phase 9.5G.4 · Save and reopen a session

**The original `session_restore.lua` now saves clean file positions on exit and restores them in a new editor process.** [Try the two-launch demo](../../README.md#save-and-reopen-a-session). Use `:bn`, move the cursor, then quit. The demo reopens with no file arguments. It uses a temporary workspace and removes it when both launches finish.

## What the user authorizes

| Permission | Effect |
| --- | --- |
| Neither | No automatic session saving or file restoration |
| `--grant-session-save OWNER` | Run the selected startup owner's exit hook with file and view metadata, then save the clean subset in private plugin state |
| `--grant-restore OWNER` | Restore a validated single-pane session if no startup file or user input takes precedence |
| Both | Restore on startup and save again on an accepted quit |

Use a trusted explicit startup plugin and `--plugin-state FILE`. K1 scopes the saved entry by owner and physical directory. Existing G.3 state at the legacy `latest` key remains available when no directory-scoped entry exists. Ordinary commands cannot directly address the host-managed `latest:/` namespace. [The CLI guide](../../src/cli/README.md#save-a-session-on-exit) gives a complete command.

## What happens on exit

1. [The terminal loop](../../src/main.k1) distinguishes explicit quit from EOF, a failed launch, a rejected quit and a signal. The editor closes the alternate screen and returns the keyboard before waiting for a worker.
2. [Session shutdown](../../src/plugins/session-save.k1) preserves pending save notifications. It checks the exact startup generation and the original directory. Runtime loads, discovered plugins and replacements cannot inherit permission. One monotonic deadline covers the plugin queue, hook exchange and child cleanup.
3. [K1 builds a snapshot](../../src/plugins/capture-snapshot.k1) with absolute paths, cursor positions, dirty flags, viewport offsets, wrapping and the original buffer indices. The hook never receives document contents. Unsafe paths do not enter the snapshot.
4. [The worker](../../native/plugins/src/lua.rs) runs the unchanged Lua filter. It checks for a single write to `latest` containing exactly the clean named subset. The host receives an acknowledgement. A guest cannot substitute a different owner, path or payload in this reply.
5. [The host](../../src/plugins/storage.k1) checks liveness and ownership again, then commits its own filtered snapshot through the checked private writer. A conflicting update or interrupted capture leaves the previous state intact. On restart the existing [restore path](../../src/plugins/restore.k1) checks the directory, live files and pending input again.

## Evidence and review

The previous checkpoint was `181b8bf`. The [frozen witnesses](../../phase95g4/baseline.json) at `7e0a01f` use Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. The original debug and release terminals agreed twice. The comparison caught 11 altered observations and a modified guest that retained dirty buffers. The original CLI trial uses a local copy named `trial` in isolated preferences. K1 uses the original script name and a private state file. Both editors actually quit and reopen.

Two independent readers challenged `2302b4c` and cross-checked the findings. The [repair](../../migration/phase95/FINDINGS.md#batch-g4) at `48b57e8` kept signal handlers installed through process cleanup, applied one shared worker deadline, protected earlier sessions on canceled startup and prevented unrelated large integer values from being rounded. [Review notes](../../phase95g4/review.md) describe these decisions.

## Verification

All 301 scored inputs matched `48b57e88ee44117d2c7cad30655467b4ad37fe30`. See the [reproduction guide](../../migration/README.md#phase-95g4-checks) and [run notes](../../migration/phase95/runs/10.md).

| Check | Result |
| --- | --- |
| [Two-launch comparisons](verified.json) | 16 public and 24 held-out journeys per build. Compared saved metadata, original indices, cursor, views, file order, dirty state and disk bytes. |
| [Additional comparisons](regressions.json) | 25 per build against both originals, including dirty selections, document writes, wrapping, long lists and Unicode. A separate [viewport probe](viewports.json) checked retention of each editor's own pre-quit screen. |
| [Native integration](live.json) | 55 checks per build covered independent permissions, conflicts, corrupted messages, multiple directories, delayed callbacks, cancellation, signals, process cleanup and the actual demo. |
| [Worker messages](channel.json) | 16 checks per VM profile, including the unchanged filter, altered values, duplicate submissions, no hook, rejection and legacy exit. |
| [Editor health](health.json) | Each build passed 19 CLI, 11 file and configuration guard and eight direct terminal checks. The clean offline build also passed. |
| [Prior checks](earlier.json) | Rust baseline, history, keyboard, rendering, file, language, plugin, service, agent, package, picker, search and restore suites passed. |
| [Input response](motion.json) | Editor median 0.154 ms and p95 0.297 ms. With session saving enabled the median was 0.085 ms and p95 0.150 ms. Both met the 16 ms target. |

Debug, optimized and K1 sanitizer builds passed 47 static and 212 runtime tests each. The Clang ASan build instrumented 865 K1 functions and the native port. Both VM profiles passed 38 tests each and both text bridge profiles passed four. No required comparison failed or was skipped. The nine registration blockers remain separate from these passing checks.

The ordinary motion test observed 320 ordered notifications. A second run moved 120 times before quitting and reopening at line 121, column 1. Both ran at 60 Hz and excluded 20 warmups. The editor-only macOS leak check found zero leaked bytes and restored the terminal after switching buffers, saving the scoped entry and keeping the legacy snapshot unchanged. The installed binaries matched the scored release pair.

## Limits and rollback

- **Scope.** One pane, at most 16 open buffers and the G.3 direct-child rules. An eligible file is existing UTF-8 text of at most 512 KiB. A forced quit discards unsaved edits. The snapshot cannot reconstruct them. K1 omits missing paths where Rust may still record the name. Panel persistence, splits and crash recovery remain open.
- **Timing and precision.** The three-second plugin deadline does not preempt a filesystem call already in progress. A rejected hook, timeout, changed private file or out-of-range integer can prevent the session write. An earlier successful document write still stands.
- **Inherited scrolling.** The [counted-motion probe](viewports.json) reached the same cursor at line 51, column 131. Before quitting, Rust showed the view starting at logical line 43 with a horizontal skip. K1 started at line 48. Each restored its own screen exactly. Repeating single movements matched. The next viewport work should revisit this difference and the existing plain `G` motion gap.
- **Compatibility.** [The inventory](inventory.json) still has four working bundled workflows and nine unsupported registrations. [G.5](../../migration/phase95/PLAN.md#follow-up-from-run-10) should start with the event and viewport requirements of indentation guides. The [full gate](../../ROADMAP.md#phase-95-acceptance) and separately authorized live provider check remain open.
- **Rollback.** Restore both executables from `phase-9.5-g-3`, remove the new save flag and use the previous state copy for G.3. That editor understands only the unscoped session key. Document files need no conversion.
