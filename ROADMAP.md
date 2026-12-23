# Red K1 migration roadmap

**Current phase · 9.5, plugin compatibility and agent integration.** This is the active schedule as of December 22, 2026. It supersedes the phase ordering in the [original migration plan](MIGRATION.md#migration-roadmap). That document is part of the immutable [Phase 0 evidence](specification/protected.sha256). Its K1 conventions, validation strategy and release checks still apply.

## Checkpoints and decisions

| Phase | Deliverable | Evidence required before moving on |
| --- | --- | --- |
| [0 through 8.1](README.md#branches) | Reference, editor, terminal, files and language tools | Preserve all completed local branches. Phase 8.1 includes symlinked settings. |
| [9](reports/phase-9/README.md) | Local Lua and Husk host pilot, read-only tools | The limited pilot passed at `c4746b6`. Keep this snapshot available throughout Phase 9.5. |
| [9.5](migration/phase95/PLAN.md) | Full Red plugin API, existing plugins and live agent integration | Compare every contract item, run the unchanged shipped plugins, verify permission and failure behavior and complete the agent acceptance checks below. |
| 10 | Detached sessions, Revide and packaging | Reconnect with dirty buffers and running plugins, preserve permissions and ordering, test native rendering and accessibility, rehearse packaging and downgrade on supported targets. |
| 10.5 | Replace transitional Rust runtimes | Repeat the same compatibility suite after each dependency replacement. Build independently of Rust Red, its crates and Cargo. |
| 11 | Retire Rust dependencies and rehearse release | Audit the dependency graph, build and test each supported target, verify persisted data compatibility, rehearse rollback, then request a cutover decision. |

Phase numbers express sequence. They do not imply calendar dates. Use one bounded batch per request, with a frozen baseline, independent review and a recorded decision. Preserve each reviewed batch on `main` and a named checkpoint. Reserve `phase-9.5` and `phase-10.5` for the completed milestones. [The snapshot helper](scripts/complete_phase.py) requires those milestones before 10 and 11 respectively. Never advance a milestone based only on generated source or a passing subset.

## Phase 9.5 acceptance

- Track all **149 host calls, 50 events and 59 Lua helpers** in the pinned Red host API 0.23.0. For every item, compare success and failure, arguments, result shape, side effects, ordering, ownership and cancellation where relevant. A partially covered item stays open. Reconcile additions and upstream fixes before declaring parity.
- Cover discovery, package-local modules, configuration, activation, reload, unloading and resource cleanup. Compare the actual unmodified bundled plugins against Red on temporary projects, including unsupported and incompatible manifests.
- Verify interactive UI and services in real terminal sessions. Exercise panels, pickers, overlays, window bars, decorations, theme changes, async work, allowed and denied process and filesystem operations, and cleanup after a guest fails.
- Route read and write tools through the editor with explicit grants, approval prompts, checked revisions, attributed undo, cancellation, reconnect and stale-result handling. Test provider conversations, streaming, failures, privacy and revocation using local recorded or scripted transports first. A separately authorized live-provider smoke test on disposable data is required before declaring live integration complete. Keep accounts, network requests and real workspace writes out of automated replay.
- Require documented coverage and evidence for every row, no unexplained mismatch, no skipped required check, and no unresolved material risk. The Phase 9.5 branch requires a full rerun and a report. [Batch status](migration/phase95/PROGRESS.json) tracks the work.

## Dependency retirement

Keep the Phase 9 worker boundary stable through Phases 9.5 and 10. Record the current dependency, replacement, evidence and rollback for each transition.

| Dependency today | Phase 10.5 replacement | Removal test |
| --- | --- | --- |
| Rust `mlua` hosting Lua 5.5 | K1 bindings to the Lua C API, retaining the Lua interpreter | Run the unmodified Lua suite against both engines. Compare table conversion, VM limits, error, cancellation and cleanup behavior. |
| Rust Husk compiler and runtime | Separate K1 compiler and runtime migration covering the 17 Husk packages and their dependencies | Freeze parser, compiler and runtime examples. Verify diagnostics, type checking, metering, reload, ABI and plugin results independently. |
| Rust Unicode bridge and three crates | K1 implementation backed by pinned Unicode data | Reuse grapheme, width, line-break, UTF-16, wrapping and editor tests. Recheck performance and retained memory. |
| [Regex bridge](native/search.rs) introduced in G.2. Uses `regex`, `regex-automata`, `regex-syntax`, `aho-corasick` and `memchr` at the [pinned versions](native/Cargo.lock). | Replace the byte-range matcher with a K1 or non-Rust implementation that preserves Unicode properties and Red's regex semantics. Keep navigation, rendering and notifications in K1. | Replay the [native comparisons](phase95g2/contract.md), invalid-input and time-limit probes, range tests and 10,000-match workload. Verify the five dependencies are gone from the editor. Roll back by restoring the prior text archive and bridge. |
| G.18 extends the [regex bridge](native/search.rs) with `grep-regex` and `grep-matcher`. See the [locked dependencies](native/Cargo.lock). | Replace the compiled line matcher with the same parsed smart case, line restrictions, empty spans, byte ranges and bounded lifecycle. | Replay the [project search comparisons](phase95g18/contract.md) and [review probes](phase95g18/review_find.py). Check that the matcher dependencies are absent. Roll back the editor and worker together. |
| Other Rust dependencies introduced before retirement | Inventory each addition with a removal plan | Build editor, guest workers and packages without Rust linked artifacts or a Rust build toolchain. Inspect the resulting dependency graphs. |

Keep each old implementation runnable until its successor passes the same tests. A failed trial returns to the last passing snapshot on copied data. Lua's C runtime and the POSIX adapter are separate from the Rust removal decision.
