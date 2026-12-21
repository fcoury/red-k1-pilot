# Benchmarks

Phase 0 records the Rust pending string's reserved capacity after each action in `.work/runs/*-capacity.json`. This measures retained paste storage only. The observer allocates and copies, so its wall time cannot measure paste latency.

In Phase 1 use the [frozen workload and timing rules](../MIGRATION.md#proposed-thresholds). Run on an idle machine, separate component and end-to-end timings, and compare the original Rust allocation policy with a disposable cleanup variant. Include allocator overhead and spare capacity for K1. Report process RSS separately.
