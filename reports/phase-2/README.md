# Phase 2 · Text coordinates and layout

**Proceed to a bounded document-buffer trial.** Red's text behavior matched across all 675 cases. Keep the new indexes local to the active text or revision. Their memory cost makes a whole-document, permanently resident index a poor starting point.

## What works

- [Coordinates](../../candidate/text/coordinates.k1) map UTF-8 bytes, Unicode scalars and UTF-16 units. Invalid scalar boundaries and split surrogate pairs remain distinguishable.
- [Document positions](../../candidate/text/document.k1) keep buffer clamping separate from strict language-server positions. A lone CR can start a new buffer line while the strict lookup still counts from the previous LF.
- [Grapheme movement](../../candidate/text/graphemes.k1), [tab stops](../../candidate/text/tab-stops.k1), [wrapping](../../candidate/text/wrap.k1) and [caret hit testing](../../candidate/text/layout.k1) run in K1. They preserve Red's ASCII shortcuts, wide-cell behavior, source ranges, separator handling and cursor tie breaks.
- A [temporary Rust bridge](../../phase2/unicode.rs) supplies the same external Unicode libraries Red uses for cluster boundaries, raw widths and break opportunities. This keeps the library versions constant across the comparison. The K1 component still requires these libraries. It operates on immutable input and has not been integrated into the production editor.

Run `env -u NO_COLOR python3 -B phase2/show.py --width 5 "hello world"` from the pilot root after [building the trial](../../phase2/README.md). In word mode the space at source offset 5 and the start of “world” at offset 6 share one visible caret. Clicking that cell selects offset 6. The script checks the entire example against Rust before printing it.

## Verification

| K1 executable | Visible | Reserved | Malformed inputs rejected | Failed or skipped |
| --- | ---: | ---: | ---: | ---: |
| Debug | 555 | 120 | 15 | 0 |
| Optimized | 555 | 120 | 15 | 0 |
| K1 sanitizer flag | 555 | 120 | 15 | 0 |
| Clang AddressSanitizer | 555 | 120 | 15 | 0 |

The [result manifest](verified.json) covers 2,700 comparisons across four builds. Each build checked 51 raw conversion cases, 51 document cases, 124 movement and tab cases, 448 layouts and one timing control. The malformed messages are additional checks. Reserved inputs stayed in a local coordinator cache. Separate worker contexts shared one OS account, so filesystem isolation was limited.

- Both Rust profiles reproduced the reference twice before translation. After correcting the wire format we repeated both runs per profile with the same visible inputs and a fresh private cohort. The [second reference](../../phase2/baseline-v2.json) supersedes [the first](../../phase2/baseline.json). No inherited failure surfaced.
- The original Rust modules passed 29 tests per profile in [debug](rust-debug.log) and [release](rust-release.log). Four static and nine native K1 tests passed in each [debug](k1-debug.log), [optimized](k1-release.log) and [runtime-linked](k1-sanitize.log) build.
- The Phase 0 reference replay and Phase 1 public regression matrix also passed. The paste module remained unchanged. No private paste cases were reused to score this component.

## Timing and memory

**Indexing accounts for most of the improvement.** The optimized workload asked 256 scattered questions about one 3,584-byte line. It included index construction and all three conversions per query. The frozen target required at least a 10% reduction in p95. The measured K1 result was below that ceiling.

| Implementation | Median per batch | p95 per batch |
| --- | ---: | ---: |
| Current Red helpers, repeated scans | 955.729 µs | 1,019.459 µs |
| K1, indexed | 2.791 µs | 2.916 µs |
| Supplementary Rust control, indexed | 3.667 µs | 4.500 µs |

The [scored measurements](timing.json) include 20 warmups and 100 samples per implementation. Every response matched, including warmups. Rust ran first and K1 second, with background activity on the Mac. The [additional Rust control](indexed.json) ran separately after scoring. It used the same input and checked all answer words. Run `env -u NO_COLOR python3 -B benchmarks/indexed.py` to reproduce the [control](../../benchmarks/indexed.rs). These timings cover repeated lookups. They exclude transport, arena reset, rendering and startup. They cannot predict single-lookup speed or whole-editor latency.

The [storage probe](storage.json) measured 143,400 bytes of K1 scratch tables for the benchmark line, and 2,621,480 bytes for 65,536 ASCII bytes. This is 40 bytes per input byte plus one extra boundary. The frame resets between requests. Before indexing large documents, test sparse checkpoints or a bounded cache of active lines. The [measurement script](../../benchmarks/text_storage.py) excludes input, output and display tables.

## Independent review

Two readers independently reviewed the frozen draft, reran one another's examples and checked the repairs. One coordinator applied one repair round. The reviewers found no ordinary conversion or layout difference. They identified three verification problems.

| Confirmed issue | Repair and verification |
| --- | --- |
| A timed operation with zero probes could omit its duration and still compare equal. | Validate the word count before dropping the duration. The [regression checks](../../phase2/regressions.py) inject the omission at decoding, comparison, manifest and witness boundaries. |
| Both original adapters truncated display columns and future tab stops above 32 bits. | Revision 2 adds high words. Both Rust builds and all four K1 executables preserved 4,294,967,296. Independent readers also checked 65,536 tabs of width 4,294,967,295. |
| K1's sanitizer flag loaded the ASan runtime without load or store checks. | The [additional build](../../phase2/asan.py) marks all 103 emitted LLVM functions for ASan, omits one unsupported optimization attribute and uses Apple Clang 21. The resulting binary references ten load/store hook variants. An independent reader verified actual calls in the generated K1 code. Precompiled Rust and K1 runtime libraries remain outside this coverage. |

The reviewer cases are separate from the frozen matrix. The behavior review also exercised 37,081 valid records per original build. The ownership review covered 4,110 records including frame reuse and 112 malformed follow-ups per original K1 build. No material disagreement remained after review. Neither this trial nor the previous paste trial establishes full memory safety.

## Provenance

- Rust Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, original baseline `7ba8db2`, draft `bcd4010`, scored revision `54af0ce`. See the [agreement](../../phase2/contract.md), [reproduction commands](../../phase2/README.md) and [exact hashes](verified.json).
- Apple Silicon macOS, Rust 1.99.1, K1 v2026.12.02, macOS SDK 27.3. The local run took about ten minutes through the supplementary control, starting at 19:10:43 UTC on December 21, 2026. Four roles, one repair round, no paid fleet. Human effort and model cost were unavailable.
- The binary adapter caps text at 64 KiB per record. Large tab expansions can still produce large output. A fresh private cohort is required for future scoring. Rollback is the unchanged Rust editor.

For Phase 3, compare sequences of scalar-range replacements, position queries and snapshot reads across revisions. Start with Unicode and CRLF edits that invalidate cached positions. Require correct text and revision after every step, then measure cache memory and update latency before selecting a storage design.
