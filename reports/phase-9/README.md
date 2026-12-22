# Phase 9 · Local plugins and read-only agent commands

**Proceed with the pilot.** Red K1 can run single-file Lua and Husk plugins, deliver ordered callbacks and invoke explicitly granted Lua tools. This phase covers the host boundary for a subset of Red 0.23.0. The full plugin platform and live agent integration remain separate work.

## Try it

Use the [example invocation](../../README.md#try-a-plugin). The [Lua plugin](../../examples/plugins/buffers.lua) reports buffer counts and saves. The [Husk plugin](../../examples/plugins/greeting.hk) sends a greeting. Enter `:Buffers`, `:HelloHusk` and `:agent buffers/CountBuffers dirty=true`. Editing one buffer changes the count. Undoing the edit restores it. See [configuration and limits](../../src/cli/README.md#plugins).

## Ownership

- **K1** owns the [registry](../../src/plugins/registry.k1), [ordered queue](../../src/plugins/dispatch.k1), [reply validation](../../src/plugins/protocol.k1) and [editor integration](../../src/plugins/workspace.k1). It resolves exact grants, copies a minimal buffer snapshot and checks the owner generation before delivering a queued call. Save notifications follow successful writes. Reload stages a new worker and keeps the old one when activation fails.
- **The optional worker** runs one process per active owner. Its [Lua adapter](../../native/plugins/src/lua.rs) uses vendored Lua 5.5 through mlua. Its [Husk adapter](../../native/plugins/src/script.rs) uses the pinned Rust embedding library. Both use bounded message output. Ordinary commands retain script state. A read-only agent invocation starts a fresh Lua VM from the active source and receives only buffer IDs and dirty flags.
- **The editor still works without either VM.** The default build retains the existing static Rust Unicode bridge and POSIX host. The optional worker requires the Rust reference at build time for the Husk crates. It does not link the Rust Red editor. The installed Red application, user settings and prior checkpoints were left alone.

## Evidence

The starting point was `phase-8.1` at `9e70a86`, including the symlinked-settings fix. The original Red worktree stayed at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. The [agreement](../../phase9/contract.md) and [reference observations](../../phase9/baseline.json) were frozen at `d6d8e32`. The initial draft was `4d033f3`. The repaired candidate was `97cc68e71d343ee00684c16e770395872d64a6b8`.

The [Rust driver](../../phase9/oracle.rs) runs the original Runtime. An [observer](../../phase9/observe.rs) in a disposable copy reads its internal dispatch queue and invokes the agent path. A multi-case reference process stalled, so the final collection used one process and one temporary home per case. Both builds agreed in two runs each. The comparator rejected ten injected faults. It also caught an actual modified Lua handler that ignored its argument. The coordinator stored the private seed outside Git.

| Check | Result |
| --- | --- |
| [Source and binary verification](verified.json) | 92 tracked inputs matched the candidate commit. Four K1 builds and both worker profiles matched their build records. |
| [Original cases](verified.json) | Each editor passed 24 public journeys with 61 steps and 20 held-out journeys with 60 steps. |
| [Reviewer cases](regressions.json) | 19 additional journeys per build, with both original profiles as controls. |
| [Interactive checks](live.json) | 13 per build. Included malformed replies, a crash, delayed output, timeout, unload, reload, snapshot filtering, order, undo and save-on-quit. |
| Native tests | 22 static and 79 runtime tests per debug, optimized and K1 sanitizer build. Independent Clang ASan instrumentation covered 482 K1 functions plus the C port. Both Rust worker profiles passed 11 tests. |
| [Command and file safety](health.json) | 19 CLI checks, 11 file and setting checks and eight PTY checks per build. |
| [Motion latency](motion.json) | Both example engines responded before 320 motions on highlighted Rust at 60 Hz. After 20 warmups, the median was 0.201 ms and p95 was 0.287 ms, below 16 ms. |

The earlier suite covered the original protected observations, editor architecture, keyboard and grid comparisons, terminal preview, saved bytes, symlinked configuration, search, syntax, formatter and LSP behavior. See [earlier checks](earlier.json). All required comparisons passed with zero skips. A run that detected changed source during repair was discarded and repeated. The separate offline editor build passed without plugin sources. The worker passed Clippy with warnings denied. On the release editor, macOS `leaks` reported zero leaked bytes at exit after loading two plugins, reloading and invoking them repeatedly, unloading one, editing and saving. This check covered the editor process only.

## Review and limits

Two independent readers reviewed the frozen draft and reproduced each other's findings. One repair round corrected the Lua declaration check, argument and result conversion, lost warnings and repeated listener failures. [Findings](../../migration/phase9/FINDINGS.md) include the limits of the observer's ordering evidence. Reviewers had separate scratch directories on one account. Isolation was procedural.

The worker is a trusted executable without an OS sandbox. Use trusted scripts. Support is limited to message actions, two events, annotated no-argument Husk commands, Lua commands and read-only Lua tools. A stalled callback can delay later callbacks up to its timeout. There is no package discovery, general editor API, live model interaction or write-enabled agent tool. Engine replacement, broader API coverage, packaging and additional platforms remain open.

## Reproduce and roll back

Follow [the check sequence](../../migration/README.md#phase-9-checks). The installed local editor and optional worker in `bin/` matched the scored SHA-256 hashes. The [run record](../../migration/phase9/runs/1.md) contains the budget, milestone hashes and next step. To disable plugins, omit all three flags. For rollback use the separate `phase-8.1` snapshot. No preferences or documents require migration.
