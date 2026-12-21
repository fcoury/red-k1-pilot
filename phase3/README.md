# Phase 3 · Mutable documents

Read the [comparison contract](contract.md) for the exact input streams, resource accounting and decision criteria. This trial runs local buffer operations in memory. The test adapter treats a save as a new in-memory baseline. It never writes a document to the filesystem.

## Run the public comparison

Start in the pilot repository root on Apple Silicon macOS. Follow the [reference checkout instructions](../README.md#reproduce-on-this-mac) if needed. Use Rust 1.99.1, K1 v2026.12.02, Apple Clang 21 and Python 3.13.16. Run the commands sequentially in fish.

```fish
env -u NO_COLOR python3 -B phase3/build.py
env -u NO_COLOR python3 -B phase3/check.py
env -u NO_COLOR python3 -B phase3/regressions.py
env -u NO_COLOR python3 -B phase3/lifetime.py
env -u NO_COLOR python3 -B phase3/show.py
env -u NO_COLOR python3 -B phase3/show.py --text "abc" --start 1 --end 2 --insert "👋"
```

- [build.py](build.py) copies the tracked Red revision into `.work/phase3/host/`. It widens six visibility declarations there and adds the [driver](oracle.rs). Red's production methods perform the edits. Keep the reference checkout and the phase-specific Cargo target separate.
- [cases.py](cases.py) generates deterministic scenarios with absolute and line-relative edits, byte and UTF-16 queries, saves, snapshot overwrites and failures. To inspect one, look up the case ID in the [frozen manifest](baseline.json). It stores hashes of every ordered action stream and its observations.
- [model.py](model.py) independently computes expected text, revisions, coordinates, saved content and snapshots using Python strings. [harness.py](harness.py) compares metadata and exact bytes after each step. The first mismatch names the step and field or differing byte.
- [check.py](check.py) builds clean copies and runs the public cases against the real Rust buffer and K1. It checks the ordinary debug, optimized and K1 sanitizer configurations, plus a separate AddressSanitizer build with verified load and store hooks. The latter instruments K1-generated code only.
- [show.py](show.py) prints an example only after the K1 and Rust histories agree. The offsets in its arguments are Unicode scalars. Use equal start and end offsets to insert and an empty replacement to delete.
- [lifetime.py](lifetime.py) holds eight snapshots, releases them in sequence, verifies the last copy and repeats 300 edits and restorations across a CRLF seam. Its 1,225 steps are separate from the original visible and reserved histories.
- [regressions.py](regressions.py) checks shared neighbors on both sides of an edit, legitimate CRLF repairs, and exclusion of warmup values from p95. These reviewer cases stay separate from the frozen suite.

## Replay one paste across the three modules

After building the [paste](../phase1/README.md) and [layout](../phase2/README.md) trials, run `env -u NO_COLOR python3 -B phase3/journey.py`. The script replays Red's recorded multiline paste as one event and as two chunks split between CR and LF. It asks the K1 buffer to hold the old document, insert the normalized text and locate the endpoint. It sends the result to the K1 layout module and checks all three stages against Rust. This is a test driver. The installed editor stays unchanged.

## Coordinator only

The initial freeze ran both Rust profiles twice against the independent model before translation. Do not replace the reference to get a green run. The source, tools, public fixtures, comparator and private input commitments are recorded separately from the candidate. The private seeds remain outside the repository. Use a fresh cohort when changing the candidate after its first score.

```fish
env -u NO_COLOR python3 -B phase3/check.py --score
env -u NO_COLOR python3 -B phase3/regressions.py
env -u NO_COLOR python3 -B phase3/lifetime.py
env -u NO_COLOR python3 -B phase3/measure.py
```

Use the first valid timing run for a frozen candidate. Retain the measurement file even if it fails. The benchmark compares the final document, all captured versions and the metadata and query answers at each step. It omits full live text from each intermediate timed response to avoid making transport the dominant cost. The correctness suite includes every intermediate byte. Neither timing includes editor input processing, rendering or filesystem writes.

The Rust adapter records a separate history transaction for every effective change. K1 delivers document state to a future history owner. A comparison of these times alone cannot establish the relative speed of the languages. The [plan](../MIGRATION.md#migration-roadmap) reserves branching history and replay for Phase 4.
