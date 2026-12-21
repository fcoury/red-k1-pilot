# Phase 1 · Detached paste trial

Frozen at the start of translation on 2026-12-21. [Phase 0](../specification/contract.md) controls case identity, fixture bytes, equivalence, normalization and exclusions. Use [the plan](../MIGRATION.md) for style, constraints, review and rollback. Keep the original Rust binaries, fixtures, scoring code and cases unchanged.

## Scope and limits

- Work locally on the pinned Apple Silicon toolchain. Start at 18:50:40 UTC. Stop by 02:50:40 UTC on December 22. Four roles total including coordinator, translator and two independent readers. At most three repairs, stop after two rounds with no progress. No paid fleet.
- Rust reference at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, pilot at `d0d66b4`. Before translation the unchanged reference must match all 30 public and six reserved cases twice per mode, pass the comparator challenges and four PTY checks. Pin the [protected inputs](../specification/protected.sha256). Never show private inputs or results to workers. Use fresh worker contexts. Same-account file permissions limit claims of blind isolation.
- Build K1 debug and optimized and run static and native tests. Check native sanitizers where supported. Score direct component observations first. Substitute only the three units in a disposable Rust host, compare the full traces, socket cases and PTY checks. Freeze the implementation before independent review and before scoring the reserved cases. Keep reviewer reproductions separate.
- Accept only with every required case run, no unexplained behavioral difference or unresolved material risk and the following operational gates met. Rollback is the original Rust binary on untouched data.

## Standalone adapter

The driver runs one persistent K1 process per owning editor or sender. This local test interface carries validated UTF-8 and is separate from Red's public JSON transport. Every integer is unsigned little endian. Read a one-byte ASCII opcode, u32 payload length and exactly that many payload bytes. Return one ASCII tag, u32 pending byte count, u32 retained pending storage, u32 reply length, then exactly those reply bytes. The maximum request is 16 MiB plus one byte. Handle partial pipe reads and writes. EOF at a request boundary releases resources and exits successfully. Fail closed on a truncated or invalid harness request.

| Op | Reply |
| --- | --- |
| S | Split text without changing pending data. Return tag S and a sequence of five-byte records, each an ASCII kind P (plain), C (nonfinal) or F (final) and a u32 UTF-8 byte length. The caller takes the corresponding consecutive slices. |
| C, F | Append a raw chunk, C incomplete and F final. Return W with empty body while pending, P with the assembled raw text on completion, or E with the exact Rust error on overflow. |
| P | A complete paste interrupts pending assembly. Return P with the raw text. |
| A | Appearance input preserves assembly. Return W with empty body. |
| R | Other input, cancellation or attachment cleanup clears assembly. Return W with empty body. |
| N | Return N with the normalized text. Normalize only after full assembly in insert mode. |
| L | Store a benchmark input outside the timed region. Return W. |
| B | Process one preloaded paste. Return B with u64 elapsed nanoseconds followed by the full normalized bytes for independent verification. |

The peer owns its pending storage across requests. The adapter owns input and output bytes until consumption. Reserved storage includes retained backing capacity, spare capacity and any regions retained solely for pending text. Report peak process RSS separately. Validate the pending count, exact bytes, kind, ordering and errors. Timeouts or a missing executable must fail the run. Never fall back to Rust on a K1 failure.

## Timing and retention

Time from the first split decision to availability of the full normalized output in owned storage. Use the same component functions as ordinary operations. The sender hands off owned chunks as in Rust, the receiver assembles them, and the final output must survive input reuse. Exclude preloading, the timer result encoding, IPC, output verification and final output disposal from the component clock. Report the separate round trip including IPC. The benchmark avoids editor rendering and JSON. Use a monotonic clock, preloaded bytes, 20 warmups and 100 samples per implementation per workload. Alternate Rust and K1 order each iteration. Use nearest-rank p95 across the 100 samples, with no trimming or reruns selected for speed.

- Small input is four repetitions of `hello, 👋\r\n`.
- Unicode boundary input is 131071 ASCII x bytes followed by `👋\r\nend`.
- Multiline input is 24576 repetitions of 62 ASCII x bytes followed by CRLF, exactly 1.5 MiB.

Each K1 optimized p95 must be at most 110% of Rust. After cancellation of 16 MiB, retain at most 10% of the Rust reference capacity. Repeat with an otherwise identical disposable Rust implementation that drops its string on cancellation. Treat equivalent gains as cleanup policy effects. Preserve all measurements, including failures.
