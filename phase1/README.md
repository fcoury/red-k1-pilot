# Reproduce the K1 paste trial

Use the [frozen agreement](contract.md) for limits and [mapping decisions](decisions.md) for the boundaries. Start at the pilot repository root on Apple Silicon macOS with the Phase 0 tools and linked Rust reference described in the [root README](../README.md). The checks require Python 3.11 or newer, Rust, the local K1 distribution v2026.12.02 and the macOS SDK.

## Visible checks

Run these commands sequentially in fish. The build uses a third Cargo target directory separate from both Phase 0 targets. The generated host and binaries are disposable. No editor installation or existing session is used.

```fish
env -u NO_COLOR shasum -a 256 -c specification/protected.sha256
env -u NO_COLOR python3 -B verification/build.py
env -u NO_COLOR python3 -B verification/run.py
env -u NO_COLOR python3 -B verification/terminal.py
env -u NO_COLOR python3 -B phase1/stage.py
env -u NO_COLOR python3 -B phase1/check.py
env -u NO_COLOR python3 -B phase1/regressions.py
```

- [stage.py](stage.py) stages a Rust host with K1 substitutions in both the sender and editor. Build only once when iterating on K1.
- [check.py](check.py) builds clean K1 copies. The direct check compares K1 output with Rust's frozen per-event observations. The integration check launches the substituted Rust probe or CLI, then applies the original Phase 0 assertions and comparator. Terminal checks use Red's own bracketed-paste replay.
- For faster visible feedback, use `env -u NO_COLOR python3 -B phase1/check.py --standalone`. This omits integration. It cannot authorize a decision.
- [regressions.py](regressions.py) checks the reviewer examples in isolation. It verifies a benchmark run cannot consume a live paste and the Rust host rejects impossible replies from a synthetic peer.
- Look under `.work/phase1/logs/` for K1 test runs and under `.work/phase1/development.json` for the visible run manifest. Results are separate from the frozen Rust files.

## Coordinator scoring

Keep the reserved corpus and its results out of all translator and reviewer inputs. Only the original coordinator has the local inputs matching the committed hashes. Do not regenerate them or silently skip them when moving machines. Verify both frozen revisions before scoring. A revised implementation needs fresh private cases after its first score.

```fish
env -u NO_COLOR python3 -B verification/holdout.py
env -u NO_COLOR python3 -B phase1/check.py --score
env -u NO_COLOR python3 -B phase1/regressions.py
env -u NO_COLOR python3 -B phase1/benchmark.py
env -u NO_COLOR shasum -a 256 -c specification/protected.sha256
```

The score records build hashes and separate case IDs at `.work/phase1/verified.json`. Each case appears once per applicable mode and layer. Run the benchmark only after compilation finishes on a quiet host. It compares complete normalized bytes for every sample, captures component and round-trip times and measures cancelled capacity against two Rust policies. A failed operational threshold produces a nonzero exit, keeping the measured results under `.work/phase1/bench.json` and `.work/phase1/samples.json`. Keep the first valid score for the decision.
