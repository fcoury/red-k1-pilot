# Red text coordinates and layout

This standalone K1 module answers the [Phase 2 batch protocol](../../phase2/contract.md) on arm64 macOS. It reads immutable UTF-8 and writes little-endian result words. Document mutation, editing commands, and undo remain outside this module.

## Build and test

Use K1 v2026.12.02 and the coordinator's local static archive built from [unicode.rs](../../phase2/unicode.rs). From the repository root, stage the archive for the desired profile. The example uses debug.

```fish
mkdir -p candidate/text/libs
cp .work/phase2/debug/libs/libredunicode.a candidate/text/libs/
env -u NO_COLOR k1 test candidate/text --debug
env -u NO_COLOR k1 build candidate/text --debug
```

Repeat both K1 commands with `--optimize` and with `--debug --sanitize`. Each test invocation runs four pure tests statically and all nine tests natively. Five native tests use the linked Unicode library. The coordinator runs the protocol comparisons independently.

## Data and ownership

- [driver.k1](driver.k1) validates counts before allocation and UTF-8 before indexing. It reads unpadded words into aligned u32 storage on the little-endian host. Revision 2 emits the high words of display columns and next stops to preserve 64-bit results. The batch must end at EOF. A bad record exits nonzero before its reply. Earlier replies and the batch count can already have been written.
- One arena owns each record's input, arguments, indexes, projections and output buffers. The driver resets it after the synchronous write and releases it on return, including error exits. All derived views expire at reset. Literal glyphs additionally borrow the source, which stays immutable throughout the record.
- [coordinates.k1](coordinates.k1) builds three dense maps in one pass. Each raw probe then costs constant time. This trades extra space proportional to the input byte count for repeated lookup speed. Operations 1 and 5 call the same function. The timed interval includes index construction, answer allocation and every result word, excluding transport. No index survives to the next batch record.
- [graphemes.k1](graphemes.k1) calls the library only for display operations. It lends the validated source and a disjoint aligned buffer for three u32s per possible cluster. The library returns a count, end bytes, raw widths and break opportunities. No pointer escapes. An impossible count, invalid boundary or incomplete coverage rejects the record. Removing this dependency requires equivalent segmentation, width and break data.
- [layout.k1](layout.k1) stores source-backed glyphs and compact space runs. [layout-wire.k1](layout-wire.k1) expands them through a bounded 4096-word buffer. Memory stays proportional to source length even for many wide tabs. Output size still grows with the expanded text.

## Compatibility decisions

| Rust location | K1 decision and risk | Regression test |
| --- | --- | --- |
| `unicode_utils.rs:189–208,339` | ASCII indexing counts each CRLF byte. Movement and count use real clusters. A single rule would change offsets. | `preserves-ascii-crlf-indexing-and-real-movement` |
| `husk-ast/src/source.rs:52–84` and `buffer.rs:1124–1174,1201–1206,1614–1625` | [document.k1](document.k1) keeps LF-only strict lines separate from buffer lines. Strict errors survive until encoding. Rounding a split surrogate would lose the error. | `keeps-buffer-and-strict-lines-distinct`, `checks-scalar-and-surrogate-boundaries` |
| `unicode_utils.rs:52,408–486` and `tab_stops.rs:35` | Controls occupy zero cells. Preserve the printable-prefix shortcut. [tab-stops.k1](tab-stops.k1) repeats the last interval and computes in host-sized cells before narrowing wire words. | `maps-combining-prefixes-and-wide-cells`, `repeats-last-interval-and-clamps-zero-width` |
| `text_layout.rs:248,320,406` | [wrap.k1](wrap.k1) measures tabs again at the next row. Only word mode hides internal separators and treats CR and CRLF as hard breaks. Omitted source offsets retain carets. | `remeasures-tabs-after-wrapping`, `consumes-an-internal-separator-run-only`, `preserves-source-when-hiding-spaces-and-clipping` |
| `text_layout.rs:183` | Binary search relies on ordered caret positions. Equal distances favor the left cell. Equal cells choose the first source offset for grapheme mode and the last for word mode. | `distinguishes-wrap-affinity-and-line-endings` |
