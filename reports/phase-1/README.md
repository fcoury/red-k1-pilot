# Phase 1 · Detached paste

**Proceed to the next slice.** Start with byte, scalar and UTF-16 coordinate conversions. The K1 paste component matched Rust and met the agreed timing and retention thresholds. Keep shipping Rust while testing the next slice. The synchronous adapter is a test fixture.

## What ran

The [K1 implementation](../../candidate/paste.k1) selects UTF-8 chunk boundaries, assembles pending bytes and normalizes newlines in insert mode. The [disposable integration host](../../phase1/stage.py) routes these operations through K1. Rust still owns transport, actions, document mutation, history, notifications and rendering. The probe exercises the sender. Real socket cases exercise the owner. The terminal replay exercises the insert path.

| Layer | Build | Visible passed | Reserved passed | Failed | Skipped |
| --- | --- | ---: | ---: | ---: | ---: |
| K1 component | Debug | 24 | 6 | 0 | 0 |
| K1 component | Optimized | 24 | 6 | 0 | 0 |
| K1 component | Debug with sanitizers | 24 | 6 | 0 | 0 |
| Red with K1 | Debug | 30 | 6 | 0 | 0 |
| Red with K1 | Release | 30 | 6 | 0 | 0 |

- The six socket cases require the integration host. The table covers 36 unique cases, with 162 executions across the five rows. [Case IDs and exact build hashes](verified.json) identify the scored inputs and binaries.
- The original reference matched its frozen trace twice per mode before translation. The comparator rejected all eight injected faults and accepted the permitted temporary directory substitution. All 16 protected files retained their hashes.
- Each K1 build passed six static and nine native tests. The three runtime-only tests require pipes. See the [debug](k1-debug.log), [optimized](k1-release.log) and [sanitizer](k1-sanitize.log) logs. Native sanitizers covered the K1 peer. The full editor ran in debug and release.
- All four real terminal replays matched the Rust baseline. The saved bytes and local language server reconstruction agreed in both full and incremental modes. Each paste issued one change notification.
- An extra direct test completed an exact 16 MiB paste from two fragments of four-byte scalars, then verified release and the next paste in all three K1 builds. The frozen limit cases test cancellation and overflow.

## Performance

The [measurement contract](../../phase1/contract.md) required optimized component p95 at or below 110% of Rust **for each workload**. A single scored run used 20 warmups and 100 samples per implementation per workload, alternating order. The harness verified every output. These are 95th-percentile times in microseconds.

| Input | Rust component | K1 component | K1 / Rust | Rust round trip | K1 round trip |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small, 52 bytes | 1.250 | 0.083 | 0.066 | 9.792 | 14.292 |
| Unicode split, 131,080 bytes | 34.167 | 8.250 | 0.241 | 1,281.208 | 1,241.209 |
| Multiline, 1.5 MiB | 482.083 | 269.083 | 0.558 | 14,477.791 | 14,044.125 |

**The small request took 4.5 µs longer end to end through the benchmark pipe.** IPC and scheduling can dominate short operations. These round trips include the request and normalized response, excluding process startup, editor rendering and application interaction. They do not predict keystroke latency.

The smallest K1 measurement is near the clock's resolution. The Mac reported 125/3 ns per tick. Forty of 100 K1 small samples fell within one tick and recorded zero. All samples were retained. Even allowing one extra tick on the K1 p95 leaves it below the 1.375 µs threshold. Avoid claiming a precise speedup. All trial builds had finished. Three CPU readings just before scoring showed 81–84% idle, with background work still present.

The [Rust control](../../phase1/bench.rs) uses the pinned sender loop, append checks and normalization code in a synchronous adapter. K1 uses its own arena for chunk copies and normalized output. The two clocks cover the split decision through availability of an owned result. The difference includes algorithm and allocator choices. See [raw nanoseconds](samples.json) and [measurements](bench.json).

### Pending storage

| Policy | Pending before cancellation | Retained after cancellation | Retained after overflow | Peak process RSS in storage test |
| --- | ---: | ---: | ---: | ---: |
| Rust, clear string | 16 MiB | 16 MiB | 16 MiB | 33.88 MiB |
| Rust, drop string | 16 MiB | 0 B | 0 B | 33.88 MiB |
| K1, free backing list | 16 MiB | 0 B | 0 B | 33.66 MiB |

The 90% reduction target passed. **The cleanup policy explains this win.** Rust achieved the same retained capacity when it dropped the string. Peak resident memory remained similar. No changes were applied to the reference or installed editor.

## Review and repairs

Two fresh readers independently compared the immutable draft with the original source. Each reran the other's cases before repair. A single coordinator repaired the Rust test adapters in one round. The K1 code remained unchanged. Both readers checked the fixes.

| Confirmed finding | Minimal reproduction | Repair and evidence |
| --- | --- | --- |
| Rust timing consumed pending text and accepted a run without a preload. | Send C(x), L(y), B, F(z). Rust returned z on F, K1 returned xz. An initial B succeeded only in Rust. | Give every timed sample a fresh owner and require L. Four cases passed on Rust and each K1 build. The frozen workloads always preload fresh peers. |
| The first host accepted impossible replies from a synthetic faulty peer. | Return P for C, W for F, or a single nonfinal record for S. | Validate opcode, pending count, capacity and chunk order before dispatch. The actual debug and release hosts rejected all three malformed responses. |

These [reviewer regressions](../../phase1/regressions.py) are separate from the reserved corpus. No real K1 peer emitted the faulty replies. The behavior reader also reported 34,907 differential operations and 154 malformed requests per profile. The ownership reader exercised 1,000 seeded operations per profile and boundary growth, cancellation and cleanup. No ordinary paste divergence was confirmed. No disputed or unresolved material finding remains within the contract.

**Remaining limits.** Multi-megabyte pipelined writes can stall if the client does not drain replies. The protocol requires a single outstanding request. The adapter relies on the outer test deadlines and caps individual requests at 16 MiB plus one byte. It must not become a production transport. The reserved cases were kept outside Git and worker contexts. Workers shared the same OS account, so this is not proof of blind access isolation. The sanitizer result does not establish complete memory safety.

## Provenance and next decision

- Pinned Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Phase 0 `d0d66b4`. Immutable draft `1d584f5651b9861354c5ace972923742cca85e4f`. Scored snapshot `f9e9ba661fc4b0a9c99609702c0f10d4b8e1a2d4`.
- Apple M5 Max, macOS 27.3, Rust 1.99.1, Python 3.13.16 and K1 v2026.12.02. The tool inventory matched the [original baseline](../phase-0.json).
- Start to scored timing completion took 9 minutes 32 seconds, 18:50:40–19:00:12 UTC on December 21, 2026. Four roles, one repair round, no hosted fleet. Human time and model cost unavailable.
- [Reproduction steps](../../phase1/README.md) cover source staging, visible comparison, private scoring, repair tests and timing. Roll back by using the unchanged Rust executable and discarding the trial host.

For Phase 2, freeze line-relative UTF-8 byte, scalar and UTF-16 offset conversions first. Include CRLF, a supplementary-plane character and decomposed accents. Check round trips, out-of-range clamping and offsets that split characters. Introduce grapheme movement and terminal widths in a separate trial before changing text storage.
