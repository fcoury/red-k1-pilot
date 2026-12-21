# Phase 2 · Text coordinates and layout

Compare behavior on immutable UTF-8 input before changing document storage. Start with scalar, byte and UTF-16 conversions. Then exercise grapheme movement, display columns, tab stops and both wrap modes. Compare with Red at `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` on Apple Silicon macOS. The previous [style and ownership rules](../MIGRATION.md#idiomatic-k1-for-red) still apply.

## Agreement

- The K1 module is `candidate/text/`, isolated from the completed paste implementation. Treat a document and every index into it as one immutable revision. Reset per-request allocations after writing the response. No file writes, threads or live editor services inside the component.
- Use Red's Rust methods and pinned Ropey/Husk helpers as the reference. K1 handles coordinate conversion independently. Only the display path may call the temporary [Unicode bridge](unicode.rs) for raw Unicode data from the same three third-party libraries Red uses. K1 owns all Red-specific policies, including controls, tabs, movement, wrapping and hit testing.
- The bridge exports `red_unicode(input: ptr, len: size, output: ptr, capacity: size): size` from `redunicode`. Provide storage for three u32 words per possible cluster, capacity in clusters. A byte count is a safe upper bound. The synchronous call borrows both buffers. It returns the number of clusters, or SIZE_MAX on failure. Each triple contains the exclusive UTF-8 end byte, raw UnicodeWidthStr width and a 0/1 line break opportunity at that end. No pointers are retained. Use static tests for pure logic and runtime tests where the bridge is called.
- Only valid UTF-8 text enters Red. Reject malformed frames and malformed UTF-8 at the K1 adapter. On invalid input exit nonzero, release owned resources and never emit an apparently successful record for the failed request.
- Run the original twice per build, check debug and optimized traces, inject the wrong value, wrong error, omitted, duplicate and reordered cases and verify an allowed timing variation. Then freeze the manifest and checks. Run public cases first, freeze the candidate and use two independent readers. Score the private cohort after repair. Keep reserved material outside Git and worker contexts. The shared account does not guarantee blind isolation.
- Eight hours from 19:10:43 UTC on 2026-12-21, at most four roles including coordinator, one translator and two readers. At most three repair rounds. Stop after two without progress. No paid fleet. Require every case in debug, optimized and sanitizer K1 runs, exact equality to Rust, no unexplained differences and no unresolved material findings.
- Target a 10% or greater reduction in optimized p95 query time for a mixed-width long line. Preload one line of 256 repetitions of `aé漢👋é\t` (last accent decomposed), 256 deterministically scattered probes including non-boundaries and oversized positions. Include index construction per batch and full conversion work. Exclude encoding, IPC and fixture generation. Warm 20 batches and time 100, nearest-rank p95. Compare result vectors for every timed batch. No blanket claim for one-off conversions. Keep a generous safety bound of 30 seconds for a full correctness pass per process.
- Rollback means continuing to use the original Red binary. This phase is a standalone component trial. Document storage, transaction ownership, full editor integration, upstream Unicode library replacement and shipping changes are out of scope.

## Batch interface, revision 2

Review of the first draft found that a 32-bit display result can hide overflow and an empty timed query can conceal an absent duration. Revision 2 preserves the original cases, adds explicit high words for the two potentially wide outputs and validates duration presence before comparison. It supersedes the first reference in commit `7ba8db2`. The scored pass also runs a separately instrumented AddressSanitizer executable. Reviewer cases remain separate from the original corpus.

All fields are unsigned little-endian u32 unless called bytes. Standard input contains a count, followed by that many records. Each record contains an operation number, UTF-8 byte length, unpadded text bytes, count of argument words, then the argument words. Standard output contains the same count, then for each record the count of result words followed by those words. Preserve order, including duplicate queries. No diagnostic text on stdout. Cap a batch at 4096 records, a text at 65536 bytes, arguments at 4096 words and a layout viewport at 4096 cells. The adapter may reject larger inputs. Use `NONE = 4294967295` for a missing optional offset. Use `MISSING_LINE = 4294967294`, `OUTSIDE_LINE = 4294967293`, `SPLIT_SURROGATE = 4294967292`, `SPLIT_UTF8 = 4294967291` for distinct errors.

### 1 · Raw text

Arguments are offsets. For each n return three words in this order.

1. `char_to_byte(text,n)` clamped to the end.
2. `byte_to_char(text,n)` clamped, with SPLIT_UTF8 for a non-boundary within the text. This guard makes Rust's prefix-slice precondition explicit.
3. `utf16_boundary(text,n)` as a byte offset or an exact error. The entire input counts here, including line endings.

### 2 · Document

Arguments are pairs (line, n). For every pair emit eight words.

1. Absolute scalar and absolute byte from canonical (line, n), using the buffer's scalar clamping.
2. LSP line and UTF-16 column from the same canonical position.
3. Absolute byte from strict LSP (line, n) using Husk `utf16_byte_offset`, or one of the three position errors.
4. Line and scalar column for absolute byte n using Ropey's containing-scalar behavior, or NONE twice past EOF.
5. Absolute scalar at n counted from byte zero, equivalent to Ropey's byte-to-char index, or NONE past EOF.

Ropey recognizes LF, CR, CRLF, VT, FF, NEL, U+2028 and U+2029. The buffer's canonical line length strips one LF and then one CR. Husk splits only at LF, preserves a final empty line and strips one trailing CR from each body. Keep these contracts separate.

### 3 · Graphemes, cells and tabs

Arguments start with fixed tab width, count of variable intervals and those intervals, followed by probes n. Widths may be zero and are clamped to at least one. Variable intervals supersede fixed width and repeat the final interval. Use Red's `TabStops` rules. Each probe emits thirteen words.

1. Grapheme count, grapheme-to-byte(n), grapheme-to-scalar(n).
2. Byte-to-grapheme(n) using the prefix convention, or SPLIT_UTF8 within a scalar.
3. Scalar-to-grapheme(n), next and previous grapheme boundary in bytes relative to byte n, or NONE.
4. Grapheme-to-column with tabs(n), column-to-grapheme with tabs(n), next tab stop and tab stop at or before column n.
5. The upper 32 bits of the grapheme-to-column result and of the next tab stop. Combine these with the low words at zero-based offsets 7 and 9. The previous stop is at most n and always fits.

Preserve the ASCII shortcuts in Red, including the differing CRLF rules for count and indexing. Control graphemes occupy zero cells except explicit tab expansion.

### 4 · Text layout

Arguments start with mode (0 grapheme or 1 word), viewport width, fixed tab width, then pairs of (row, column) hit tests. Use `TextLayout::new` semantics, including source ranges and caret affinity. Emit the row count. For each row emit start and exclusive end in source graphemes, break (0 end, 1 soft, 2 hard), rendered byte count and each rendered byte as one word. Then emit the number of caret positions and all (row, column) pairs. Finally emit one nearest source offset per hit or NONE. The original text remains unchanged. A zero-width viewport has no rows and one default position per cursor boundary.

### 5 · Timed raw text

Same queries and output as operation 1 with one elapsed-nanoseconds word prepended. Use identical conversion logic in both operations. Time from before constructing any text index through production of all answer words. Only this word is excluded from equality. No timed input may reuse an earlier record's index.
