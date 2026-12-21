# Phase 3 · Bounded document buffer

**Question.** Can a K1 document own mutable UTF-8 text, immutable snapshots and incrementally maintained coordinates while bounding the memory and update costs that Phase 2 exposed?

## Scope and decision

- Use the [original plan](../MIGRATION.md), the Phase 2 position rules and Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. The Rust [driver](oracle.rs) calls the actual buffer in an isolated copy. The only library edits widen access to six methods. Use memory only. No terminal, network, filesystem saves, undo replay, marks, recovery process, readonly documents or editor installation.
- K1 owns all text and indexing. Use immutable, shared text chunks or an equivalent persistent representation. Retain untouched storage and summaries across an edit. Handle boundaries that split Unicode scalars in storage by construction or explicitly. Reconcile CRLF across chunk boundaries. A change must leave old snapshots and the last saved baseline readable. Release detached storage on last reference, including reset, slot overwrite, failed input and shutdown. No full text or dense per-byte index rebuild on local edits. No K1 calls into Rust.
- Run Red twice per build in debug and release. Confirm with a separate Python text model. Require a wrong byte, wrong error, stale position, stale snapshot, omitted step and spurious revision to fail. Verify permitted differences in timing and storage counters. Pin tools, inputs, comparator and original before translation. Keep private cases outside worker contexts and score them after freezing the reviewed draft. The shared OS account limits blind isolation.
- Check every step in the correctness suite, including full live text, selected snapshot bytes, empty results, sequence, errors and exact dirty state. No missing, skipped or unexplained cases. Run debug, optimized and separately instrumented AddressSanitizer binaries. Keep reviewer cases separate. Two independent readers, one translator, one coordinator, three repair rounds maximum. Stop after two rounds without progress or by 03:22:49 UTC on December 22, 2026 (eight hours). No paid fleet. Leave the installed editor untouched.
- **Resource gates.** For a 1 MiB document with four live snapshots, 20 warmup edits and 100 measured dispersed one-scalar replacements, keep total retained index storage at or below 4 MiB and retained UTF-8 capacity at or below 3 MiB. Count every live and saved version, spare capacity and snapshot metadata once per physical allocation. This index ceiling is at least a 90% reduction from a single Phase 2 dense mapping. A measured edit may rebuild summaries for at most 64 KiB of text. Require optimized K1 p95 below 1 ms per edit and below 1 ms per interleaved coordinate query. Include all edit work through dirty and revision updates, excluding serialization and diagnostics. Use nearest-rank p95 and retain all samples. Report Rust timings as context. Red also records undo, so the timing paths do different work. No claim about full editor latency.
- Commit on main. Preserve a passing final report as phase-3 at that commit. If the gates fail, record the decision and leave the phase open. Rollback means retaining the existing Rust buffer.

## State and coordinates

The transport is a local test adapter. All integers are u32 little endian. Revisions and durations use two words, low first. All text is raw validated UTF-8 without padding or normalization. A stream starts with mode (0 correctness, 1 measurement) and record count (1 through 4096). Each record contains six words `op, a, b, c, d, payload_bytes` followed by that many bytes. The first operation must reset. Ignore unused numeric arguments. Only reset and the two edit operations can carry text. Reject invalid framing, bad opcodes, invalid slot IDs, invalid flags, invalid UTF-8, truncated records, trailing data or a payload larger than 2 MiB by exiting nonzero before emitting that record. Earlier completed records may have been emitted. Empty input is invalid.

| Op | Meaning | Arguments |
| --- | --- | --- |
| 0 | Reset and release all prior state including snapshots | Text is the entire document. a=0 exact clean file, a=1 recovered with unknown baseline and initially dirty, a=2 unnamed scratch (empty input becomes one LF). b and c supply initial revision low and high. Save count starts at zero. |
| 1 | Replace an absolute half-open Unicode scalar range | [a,b) with payload. Reject reversed or outside ranges. May split CRLF. An empty range inserts and an empty payload deletes. |
| 2 | Replace a canonical half-open range | (line a, scalar column b) to (line c, scalar column d). Clamp both independently. Reject a reversed resolved range. |
| 3 | Mark current text saved in memory | Clear dirty, set the trusted baseline, increment save count even if already clean. |
| 4 | Capture immutable snapshot | a is slot 0–7. Overwrite releases the previous snapshot. |
| 5 | Read snapshot | a is slot. Return its original bytes and captured revision low, high, dirty and save count in q0–q3. |
| 6 | Release snapshot | a is slot. A second release reports missing. |
| 7 | Resolve position | a is line, b is scalar column. Return absolute scalar, byte, LSP line and UTF-16 column in q0–q3. |
| 8 | Resolve absolute byte | a is byte. EOF is valid. Within a scalar use the containing scalar's starting byte. Return line, raw scalar column, absolute scalar and starting byte. |
| 9 | Read current text | Include the current bytes even in mode 1. |

Line and offset numbering start at zero. Ropey recognizes LF, CR, CRLF (one break), VT, FF, NEL, U+2028 and U+2029 and a final empty line. For canonical positions on a real line remove one LF then one CR from the line's scalar extent. Preserve the other separators. Out-of-range lines clamp to document EOF. Byte queries return raw positions even in CRLF. For op 1 the original expands internal CRLF boundaries using `scalar_replacement` to preserve the requested scalar image. Exact replacement of an identical range is a no-op. Every effective replacement advances revision once, wrapping at 64 bits. Dirty is exact content inequality with the most recent saved text. An unknown baseline stays dirty until saved. Rejected operations preserve state.

## Output

Return record count, then one response for each action. Each response has 19 words followed by live and snapshot bytes in that order.

- 0–7 are status, revision low and high, dirty (0/1), save count, UTF-8 length, scalar count, line count.
- 8–11 are q0–q3, all zero unless specified on a successful read or query.
- 12–16 are elapsed ns low and high, retained index bytes, retained text capacity and bytes reindexed by this operation. Include indexes for all versions and count actual payload capacities. A small fixed stack owner may be reported separately. Exclude temporary request, formatting and output buffers. Rust leaves the three storage counters zero. Always emit the five words. Record but exclude these words from cross-language equality.
- 17–18 are the live and snapshot byte lengths on the wire. In mode 0 always send the full current bytes, in mode 1 send them only for op 9. Send snapshot bytes only on a successful op 5.

Status codes are 0 success, 1 unchanged edit, 2 invalid scalar range, 3 empty snapshot slot, 4 resulting text above 2 MiB, 5 byte past EOF. Check range before size. Errors are recoverable. Snapshot slots are independent of document revisions and save count. Reads and metadata must not change the buffer.
