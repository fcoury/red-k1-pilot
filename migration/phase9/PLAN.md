# Plan

Implement the three units in [run 1](runs/1.md) on top of the [native editor](../../src/README.md). The [phase contract](../../phase9/contract.md) pins scope, limits and acceptance. The [interface](../../phase9/abi.md) defines the separate K1 editor and optional VM process. Reuse the pinned Rust checkout for the original and for building the Husk VM dependency. Leave the other migration alone.

Recover the active run with `env -u NO_COLOR python3 -B ~/.codex/skills/migration/scripts/progress.py --dir migration/phase9 status`. Check the reported time left and actual hashes before resuming. Keep earlier checkpoints fixed. For rollback use the phase-8.1 executable with no plugin flags. The plugin pilot does not migrate files or settings.
