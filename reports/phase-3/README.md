# Phase 3 · Document buffer and snapshots

**Proceed to a bounded history trial.** The K1 buffer matched the pinned Rust editor on every required step and passed the five resource gates. K1 took longer than Rust for both edits and position lookups. Keep the existing editor in service and revisit lookup scaling before lifting the 2 MiB cap.

## What changed

- [Document](../../candidate/storage/document.k1) owns replacement, save markers, dirty state, revisions and eight reusable snapshot slots. Inserting and deleting are half-open scalar replacements. An identical edit preserves the revision. Restoring the saved text advances the revision and clears dirty state.
- [Storage](../../candidate/storage/chunks.k1) splits UTF-8 into immutable chunks of up to 2 KiB. Each version has its own list of pointers. Snapshots share text and counts. The final reference releases the underlying chunk.
- [Coordinates](../../candidate/storage/coordinates.k1) uses byte, scalar, UTF-16 and line-break counts to skip intact chunks. A seek decodes at most one chunk. Local edits rebuild summaries for changed bytes and the edges that must be joined, including newly formed CRLF pairs.
- The [standalone adapter](../../candidate/storage/driver.k1) validates input and records exact state after each operation. The storage module is pure K1. The separate Phase 2 display module still uses its temporary Unicode library bridge.

To inspect an edit, run `env -u NO_COLOR python3 -B phase3/show.py`. The [sample output](show.txt) shows a snapshot retaining the original emoji after replacement. Restoring the bytes returns the document to a clean state at revision 2.

The [three-module replay](journey.txt) sends a paste as one event and as two fragments separated between CR and LF. Both routes produce the same raw text. K1 normalizes it, edits the document, reads the original snapshot and lays out the result. The [driver](../../phase3/journey.py) checks the result against the original paste trace, Rust buffer and layout oracle. It coordinates standalone programs. There is no production integration or on-disk save in this phase.

## Comparison results

| Build | Visible actions | Reserved actions | Malformed histories rejected | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: | ---: |
| Rust debug | 4,128 | 3,858 | 17 | 0 | 0 |
| Rust release | 4,128 | 3,858 | 17 | 0 | 0 |
| K1 debug | 4,128 | 3,858 | 17 | 0 | 0 |
| K1 optimized | 4,128 | 3,858 | 17 | 0 | 0 |
| K1 sanitizer flag | 4,128 | 3,858 | 17 | 0 | 0 |
| Clang AddressSanitizer on K1 | 4,128 | 3,858 | 17 | 0 | 0 |

- The [62 histories](../../phase3/baseline.json) contain 7,986 distinct action steps per build. The Rust buffer ran twice per profile before translation. Both profiles agreed with an [independent Python model](../../phase3/model.py) on every step. The verification driver compares exact live and snapshot bytes, metadata, positions and error categories.
- The comparator rejected seven injected faults, including stale positions, altered snapshots and incorrect dirty restoration. It accepted the two permitted diagnostic changes. No inherited failures appeared. The [verification record](verified.json) lists the executable and source hashes.
- Six static and ten native tests passed in each of the [debug](k1-debug.log), [optimized](k1-release.log) and [K1 sanitizer](k1-sanitize.log) builds. The separate Clang build marked 77 generated functions and verified load and store hooks. Precompiled runtime code is outside that coverage.
- The earlier Rust reference matrix and all 555 visible Phase 2 cases passed again. The temporary Rust host widens six method visibility declarations. Its transaction, snapshot and position calculations come from Red. The original linked worktree remained clean.

## Resource gates

The [measurement](measurement.json) uses a 1 MiB mixed UTF-8 document, four live snapshots, 20 warmup edit/query pairs and 100 measured pairs. The timer includes the dispatch and revision and dirty-state work. It excludes serialization, input validation and diagnostic reporting. The driver verifies the final text, all four older versions and every intermediate query and metadata result. Timed responses omit intermediate document bodies.

| Gate | K1 observed | Limit | Result |
| --- | ---: | ---: | --- |
| Edit p95 | 12.375 µs | < 1,000 µs | Pass |
| Position lookup p95 | 10.833 µs | < 1,000 µs | Pass |
| Maximum retained index storage | 58,576 B | ≤ 4 MiB | Pass |
| Maximum retained text capacity | 1,214,464 B | ≤ 3 MiB | Pass |
| Maximum text reindexed per measured edit | 2,048 B | ≤ 64 KiB | Pass |

**Performance tradeoff.** The Rust release control measured 5.625 µs per edit and 1.334 µs per lookup at p95. Rust additionally recorded an undo transaction. The test compares different storage strategies and amounts of work, so it does not isolate language speed. Background activity was present on this Mac. Only the first scored run was used. All samples, including warmups, are preserved.

**Storage tradeoff.** The first revision used 37,656 bytes of index storage and 1,048,576 bytes of text. The peak counts include the saved state, slot directories and spare pointer capacity, charging shared chunks once. These figures exclude allocation headers, transient edit buffers and process RSS. The [separate lifetime check](lifetime.json) held eight snapshots without increasing 131,584 bytes of text capacity, released all but five live bytes on the last drop, repeated 300 edit/restore cycles, and found zero retained text after reset.

## Independent review

Two independent readers reviewed the frozen draft and verified the repairs. The behavior reader found no text differences across 5,780 extra steps. The ownership reader predicted the allocation counters independently across 4,096 steps. Both identified an avoidable copy at chunk edges. One coordinator repaired the draft in one round.

| Finding | Evidence and resolution |
| --- | --- |
| Editing one scalar at a boundary rebuilt an unchanged neighbor. | At offset 1,024 in a 2,049-byte file, reindexing fell from 2,049 to 1,025 bytes. A whole-chunk deletion now reindexes zero surviving bytes unless a CRLF forms across the join. Private, partially filled chunks can absorb typing. |
| Timing retained the warmup count but discarded its values. | The report now preserves 20 warmup values separately from the 100 measured samples. A synthetic ordered series verified the p95 rank. |

The [13 boundary histories and timing regression](regressions.json) are separate from the original cases. Both readers reran the fixes. The follow-up behavior check covered 6,671 steps. The ownership check also verified repeated inserts coalesce and all snapshots retain their original contents. No unresolved material discrepancy remained within scope.

## Limits and next decision

The buffer is single-threaded. Directory copies and seeks are linear in the number of chunks. Exact dirty comparisons may inspect the entire text. The trial covers documents up to 2 MiB and explicitly managed in-memory snapshots. No claims about unlimited documents, crash recovery or concurrency follow. Private seeds stayed out of Git and worker contexts, with limited access isolation because all roles shared one OS account.

For Phase 4, reuse the single mutation path. Start with multi-edit transaction boundaries, cursor restoration, undo and redo. Verify that one logical input produces one history entry, replay preserves exact CRLF and Unicode bytes, and adjacent histories stay independent. Keep branch selection and pruning under a dedicated history owner.

- [Build and reproduce](../../phase3/README.md) · [Frozen agreement](../../phase3/contract.md) · [K1 API and lifetimes](../../candidate/storage/README.md)
- Rust reference `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, baseline `1e1d4a1`, first draft `c3ac221`, scored revision `80dc538`.
- Apple Silicon macOS, K1 v2026.12.02, Rust 1.99.1. The run through timing took 14 minutes 41 seconds from 19:22:49 UTC on December 21, 2026. Four roles, one repair round, no hosted fleet. Human effort and model cost were unavailable.
- Roll back by using the unchanged Rust editor. No user document or installed binary was modified.
