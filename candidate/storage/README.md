# Phase 3 document storage

From the pilot root, run `env -u NO_COLOR k1 test candidate/storage --debug`
and repeat with `--optimize`. Build with `env -u NO_COLOR k1 build candidate/storage --optimize`.
The executable reads the [Phase 3 stream](../../phase3/contract.md) on stdin
and writes binary replies to stdout on the little-endian trial host.

## API and lifetimes

- Start with a zeroed `document`, register `defer doc.release()`, then call
  `reset`. The driver validates UTF-8, the 2 MiB input limit, unsigned wire
  coordinates and slot IDs 0–7. Input spans need live only through the call.
- `live.resolve` converts line and scalar column to an absolute scalar,
  UTF-8 byte, clamped line and UTF-16 column. `live.byte-to-position`
  returns the raw position of the containing scalar, including inside CRLF.
  Both return values independent of the document.
- `replace` owns the half-open scalar edit. Direct scalar addressing preserves
  the bytes Red's `scalar_replacement` must add back around a split CRLF.
  Failed or identical edits leave the revision, saved text and indexes intact.
  `mark-saved` trusts the current version. Dirty compares exact bytes across
  chunk boundaries, even when a restored document has a different partition.
- Each version owns a directory of references to immutable chunks. Assignment
  borrows a version. Only `shared` creates another owner. A live borrow ends
  on edit, a saved borrow on save, and a captured borrow on slot overwrite
  or release. Reset and shutdown end every borrow. The last reference frees
  the chunk and its byte allocation. Reference counts require one thread.

## Cost and diagnostics

A chunk holds up to 2 KiB of UTF-8 plus byte, scalar, line break and UTF-16
counts. Splits preserve scalars and CRLF. A splice re-chunks its insertion
and any partially edited edges together, so a new CRLF stays intact.
Whole neighbors keep their text and counts unless a new CRLF spans the
boundary. For repeated typing, one small unshared neighbor can absorb
the insertion to avoid producing one chunk per key. Directory copying and lookup
take linear time in the number of chunks. Each seek decodes at most one
chunk. Exact equality can compare the whole document in the worst case.

The index counter includes the fixed document with all slot headers, each
directory's full pointer capacity, and each distinct chunk header. The text
counter sums exact-length payload allocations once each. Neither includes
allocator internals or temporary buffers. Reindexed bytes count text fed to
new chunk summaries. The timer surrounds dispatch through revision and dirty
updates, excluding validation, counter reporting and serialization.
