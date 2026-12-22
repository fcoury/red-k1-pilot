# Phase 9.5E · Local plugin services

**The local service trial passed.** Lua commands can schedule work, run a preapproved tool, inspect a directory and search saved files. K1 keeps the terminal responsive and owns the lifetime of each operation. [Try the examples](../../README.md#try-local-plugin-services). Full [Phase 9.5 compatibility](../../ROADMAP.md#phase-95-acceptance) remains open.

## What to inspect

- [Red's cursor example](../../examples/services/debounce.lua) replaces a pending timer whenever the cursor moves. After 40 ms of quiet it prints the current mode. [The scheduler](../../src/plugins/services.k1) targets a specific generation. A queued timer remains cancellable until dispatch.
- [Red's GitVersion example](../../examples/services/version.lua) runs only with the grant for `version/git` and the exact argument `--version`. Both templates match the pinned Red sources byte for byte and use [Red's license](../../native/plugins/RED-LICENSE). The [VM bindings](../../native/plugins/src/services.lua) retain callback functions and forget process topics on exit.
- [The process adapter](../../src/platform/jobs.c) starts a separate process group, reads stdout and stderr independently, counts raw bytes, and drains the remaining output before reporting exit. The active owner retains a job across a failed reload. Successful replacement or unload drops the original resources.
- [The workspace example](../../examples/services/workspace.lua) exposes a directory picker and a text search. [File queries](../../src/plugins/file-queries.k1) check the command grant and use [open directories](../../src/platform/walk.c). The editor and plugins share [incremental literal matching](../../src/language/search.k1). The display snippet uses scalar indices, while the file location uses UTF-8 byte columns.

## Evidence

The starting checkpoint was `b05a01d`. The [frozen baseline](../../phase95e/baseline.json) at `95e6368` uses Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, API 0.23.0. Each Rust profile ran twice in fresh homes. The comparator rejected 13 altered observations and an actual script that omitted cancellation.

**The original CLI simulates services.** Red's fixture controls time and supplies process events. It accepts explicit replies for file queries. These comparisons establish Lua behavior with those inputs. The native checks separately exercise real clocks, local tools, file bytes, permissions, UI and teardown in disposable workspaces. They do not establish full native Red filesystem or scheduler parity.

Two independent readers challenged `2b395d1` and repeated each other's findings. One repair round addressed process descendants, raw byte accounting, directory errors, return counts and timer conversions. See [the review record](../../migration/phase95/FINDINGS.md#batch-e). Commit `0c39a7d` passed the service comparisons. An earlier dialog test then exposed a random path collision on both D and E. The corrected harness preserved the keys and expected result and added a deliberate parent-path match. The original picker journey passed 24 repetitions. All 198 final inputs matched `6e43fe347f19bdd09a4d9e549f0457a8a6e1c019`. The [renewed service cohort](../../phase95e/reserved-v2.json) used the same four editor and two worker binaries as the first score.

| Check | Result |
| --- | --- |
| [CLI versus terminal](verified.json) | 24 public and 24 reserved service journeys per build. Matched script results, selected file, revision and text. Checked disk bytes separately. |
| [Additional cases](regressions.json) | 35 comparisons per build, including callback IDs, return counts, missing and regular paths, nested timers, cancellation, Unicode, exact argument vectors and output order. |
| [Live terminal](live.json) | 16 checks per build. Included both original templates, displayed matches, cancellation, stream overflow, denied grants, directory boundaries, process cleanup, reload and input during a slow job. |
| [Native service checks](../../phase95e/port_test.c) | ASan and UBSan covered exact argv, minimal environment, line and aggregate limits, child exit, cancellation, reaping, pinned parents, swapped leaves, links and FIFOs. |
| [Worker checks](../../phase95e/channel_e.py) | Real Lua worker frames, callback identity, stop and late replies. Both worker profiles passed 31 native tests, including denied service calls by agents and listeners. |
| K1 builds | Debug, optimized and K1 sanitizer each passed 35 static and 147 runtime tests. Clang ASan instrumented 720 K1 functions and the native adapter. Both Unicode profiles passed two tests. |
| [Standalone editor](health.json) | 19 CLI checks, 11 file and setting checks and eight PTY checks per build. The clean offline editor build also passed the smoke checks. |
| [Earlier suites](earlier.json) | Protected Rust, history and lifetime, keyboard, rendering, terminal, files, language, plugin host, document, workspace, package and dialog checks passed. |
| [Cursor latency](motion.json) | Both guest engines and the visits package active. Median 0.642 ms and p95 4.279 ms. |
| [With a slow provider](provider.json) | A real child signalled readiness, waited during all 320 motions, then exited successfully after release. Median 0.554 ms and p95 4.202 ms. |

Both runs sent 320 keys at 60 Hz, excluded 20 warmups, checked each cursor notification in order and met the 16 ms p95 budget. The macOS editor-only leak probe reported zero leaked bytes and restored the terminal after eight rounds of timers, tools, searches, dialogs and reloads. The three most sensitive terminal checks also passed three repetitions per debug and release pair. The installed programs matched their evaluated hashes. Final required comparisons had no failures or skips. See [reproduction instructions](../../migration/README.md#phase-95e-checks) and [run 5](../../migration/phase95/runs/5.md).

## Limits and rollback

- Use trusted local workers, tools and workspaces. The permission check restricts what a Lua command may launch. It cannot sandbox the executable itself or contain a tool that deliberately detaches from the owned process group. The tool may have the user's OS privileges. No account or live agent integration participated in the trial.
- [Service limits](../../src/cli/README.md#local-plugin-services) include a fixed argument vector, a minimal environment, no process input, 30 seconds per job, 256 KiB per line and 2 MiB of combined output. Invalid UTF-8 produces an error. The two streams can interleave.
- Read-only listing and literal search use the pilot's root ignore rules and an additional file grant. They skip hidden paths, links and special files. The search checks saved text only. The worker waits for a file query within the active command, including for callback-style APIs.
- File mutation, watches, path indexing, regex, asynchronous search updates, companion RPC, Git status, language-service APIs, additional UI surfaces and agent integration remain open in [the register](../../migration/phase95/coverage.tsv).

To roll back, restore the matched editor and worker from `phase-9.5-d`. Remove the new service grants and scripts from the command line. No persistent format changed.
