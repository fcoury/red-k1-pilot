# Phase 6.5 · Application architecture

The user approved an architectural phase before file support. Keep the Phase 6 preview, introduce a central editor and repair the two recorded keyboard differences. Keep the standalone CLI, native terminal lifecycle, real files, new commands and new visible features in Phase 7.

## Boundary

- One K1 editing core in `src/` owns editor decisions, the active document and its history, input state and window layout. Separate buffer lifetime from per-window cursor and scroll state. A shared buffer has one document and one undo tree. Preserve Phase 4's single mutation path. Leave hooks for additional buffers through explicit identity, without adding file switching to the UI.
- Use K1 companion methods and native module boundaries. Rendering reads prepared state. Repainting or skipping a paint must not change editor state. Keep input, frame serialization and the interactive Python host outside the core. The app boundary accepts typed inputs and exposes the work a host must perform. No fake filesystem or unused service APIs.
- Keep one copy of each production implementation. Move trial drivers and executable-only tests out of the core. Preserve prior branches, the checked-in reference observations, original Rust drivers, seeds, comparators and historical reports. Preserve existing preview commands. Document source locations, the build graph and invalidation of borrowed data.
- Correct Vim horizontal navigation on CR-only input and Helix word selection across combining marks and symbols in the owners of those decisions. Cover each through the original keyboard and rendering protocols. Confirm text, selection, cursor, status, deletion, undo and redo. Avoid scenario-specific decisions.

## Evidence

Start at `fe07801996ed7044898d826c52739c9c7fb44a9e` with the pinned Rust revision and toolchain. Verify previous protected inputs before moving code. The old Phase 6 manifest pins the old candidate as a dependency. Version the dependency mapping explicitly for this phase and require the same original Rust observations for every unchanged case. Preserve exact hashes of unchanged lower-layer sources, adapters and the comparison surfaces. Pin new corrections and fresh reserved variations against two repetitions per Rust profile before editing the K1 implementation. Keep seeds outside Git and outside worker contexts.

Run the existing Phase 0–6 correctness suites including public regressions, malformed inputs and previous reserved cases where available. Treat historical reserved cases as regressions. Use fresh reserved cases only after final review. Require debug, optimized, sanitizer and independent Clang ASan runs for the changed components. Compare live terminal output and terminal restoration, repeat the Phase 5 typing and Phase 6 motion checks with the same limits, and verify the in-memory preview remains usable. Do not overwrite previous reports. Use temporary homes and disposable inputs throughout.

The coordinator owns the baseline, build adapters, Git and scoring. One translator owns K1 changes and repairs in the new source and adapter paths. Two independent readers review the frozen draft and cross-check findings. Keep confirmed regressions. Allow up to three repair rounds and stop after two without progress or eight hours from 20:42:42 UTC on December 21. Require all in-scope checks to pass with no unexplained differences. Save the report on main and the local phase-6.5 branch.
