# Phase 4 · Transactions and branching history

**Decision.** Can K1 reproduce Red's buffer-local undo tree, cursor restoration, mark movement, dirty state, pruning and recovery while keeping history proportional to edits?

Use the [migration plan](../MIGRATION.md), Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` and Phase 3 `6164bc7`. The K1 module at `candidate/history` depends on the existing `../storage` module. All mutations, including replay, pass through its document.replace. The trial covers one document at a time. Mutable state and checkpoints are local. There are no editor commands, services or disk saves. Capture and restore an independent in-memory checkpoint, including pending edits finalized on its copy. Red serializes the cloned undo tree in this adapter. Compatibility with Red session files, UUIDs, clocks, attributed macro merging, selective revert and full UI integration are outside this trial.

## Comparison and budgets

- Compare the actual Red buffer and history with a separate Python model twice per Rust profile. Only widen visibility in the existing Phase 3 build. Extract the original mark transform unchanged. Freeze agreement, drivers, cases, model and comparator before translation. Require rejection of wrong text, wrong error, missing response, stale cursor, stale anchor, incorrect branch, reversed replay and spurious undo steps. Timing and allocation figures may differ.
- Compare full live bytes, dirty flags, revisions, cursor, marks, node topology, branch choices and the applied edit sequence after each action. Require all cases in debug, optimized, K1 sanitizer and separately instrumented ASan builds. Reject malformed streams cleanly. No unexplained differences or unresolved material risks. Use fresh held-out histories outside Git and worker contexts. Workers share an OS account, limiting isolation. Freeze an immutable draft and give two independent readers the original, agreement and code. Cross-check, repair and rerun. Keep reviewer cases distinct.
- On a 64 KiB document, build 32 single-scalar transactions with a 16-node limit. Retain at most 64 KiB of dynamic history allocations with at most 16 nodes. For 20 warmup and 100 measured undo/redo pairs require optimized K1 p95 under 1 ms in each direction, nearest rank. Preserve all samples. Include replay, mark, cursor and dirty updates. Exclude transport, input validation and output projection. Compare each result and full final state against Red. A separate run of 1,024 adjacent typed characters must commit as one node with one replacement, retain at most 16 KiB of dynamic history storage and undo in one action.
- Four roles including coordinator and one translator. At most three repair rounds. Stop after two rounds without progress or by 03:45:36 UTC December 22 (eight hours). No hosted fleet. Keep the Rust editor unchanged. Only a passing report earns the local phase-4 snapshot on main.

## Protocol

Unsigned little-endian u32 words, unpadded valid UTF-8. The stream begins with mode (0 correctness, 1 measurement) and count (1–4096). Each record has six words `op,a,b,c,d,n` and n payload bytes. Read inputs fully before accepting a record. Reject invalid framing or UTF-8, truncated or trailing data, an initial operation other than reset, invalid slots/affinities, opcodes above 16, payloads over 512 KiB, payloads on operations other than 0 and 2, and caps above 512. Exit nonzero before replying to that record. Ignore unused arguments. A reset releases everything including the checkpoint. Revisions wrap at u64. Coordinates in edit and mark requests are absolute Unicode scalars. Cursor triples are opaque grapheme x, line y and viewport top from the host. Preserve the exact triples without UI clamping.

| Op | Operation | Behavior |
| --- | --- | --- |
| 0 | Reset | Exact payload as clean text, trusted saved baseline. a = maximum nodes (zero means one), b and c = initial document revision low and high. Cursor and history revisions zero. |
| 1 | Begin | a,b,c = before cursor, d = numeric label. First begin sets the cursor and opens a transaction. Nested begin keeps the existing transaction and cursor, status 1. |
| 2 | Replace | Replace [a,b) with payload. Require an active transaction. Reject reversed or outside ranges, then results above 512 KiB. Expand a start between CR and LF left by one and prepend CR. Expand an end between CR and LF right by one and append LF. Identical replacement returns 1. Effective replacement advances document revision once, updates marks and records both images. |
| 3 | Commit | If active, set current cursor to a,b,c and close. A missing or empty transaction returns 1. A real commit appends a child and selects it for redo. |
| 4, 5 | Undo, redo | Block while active. Replay edits backward for undo, forward for redo. Return 1 at a boundary. Restore before or after cursor respectively. |
| 6, 7 | Select previous, next redo child | Block while active. With no children return 1. Otherwise clamp at ends and return success even if unchanged. |
| 8 | Mark saved | Save the live text and current history revision independently, including during an open transaction. |
| 9 | Set capacity | Block while active. Set a, clamping zero to one. If total nodes exceed it keep only the newest suffix of the current ancestry, reindex in commit order and discard other branches. At root drop all nodes. |
| 10 | Set mark | a = slot 0–3, b = scalar offset, c = affinity (0 left, 1 right). Reject past EOF. |
| 11 | Capture | Replace the checkpoint with an independent copy of text, saved baseline, history, branch choices, cap, marks, cursor and revisions. Finalize an active transaction at the current cursor on the copy alone. |
| 12 | Restore | Restore the checkpoint, discarding live changes including unfinished edits. Checkpoint remains usable. Return 4 if missing. |
| 13 | Move cursor | Set a,b,c without changing text or opening a transaction. |
| 14 | Inspect | No mutation. Always report full document and node data. |
| 15 | Drop checkpoint | Release it. Return 4 if missing. |
| 16 | Cancel empty | Close only an active empty transaction. Otherwise return 1. |

Status codes are 0 success, 1 no operation, 2 invalid range or mark, 3 active-state precondition failed, 4 missing checkpoint and 5 document size exceeded. Errors preserve state.

**History rules.** Use the [Red undo implementation](../reference/src/undo.rs) and [buffer replay](../reference/src/buffer/history.rs). The first history revision is zero. Each nonempty commit gets the next monotonically allocated revision, starting at one, even after a fork or pruning. An undo selects the parent revision, and redo the child's revision. Redo uses the selected child of the current node (or virtual root), defaulting to newest. Undo preserves branch selection. Saved history revision is independent of whether live bytes exactly equal the last saved bytes. Consecutive pure insertions exactly at the prior insertion end merge within a transaction. No-op or rejected edits preserve the merge opportunity. A merged insertion replays as one edit. Each replay replacement increments the document revision, even if a transaction has net zero effect.

For each concrete edit (start, end, inserted scalar count), marks before start stay put. Marks at or beyond end except start shift by the length difference. Marks on start or covered by the edit move to the chosen replacement edge. Mark slots are independent of cursor restoration. Never restore marks from an undo node. Update them in actual edit order.

## Response

Emit record count then, for each operation, exactly 29 header words, zero or more edit triples, then node records, then live UTF-8 bytes.

| Word offsets | Meaning |
| --- | --- |
| 0–5 | Status, document revision low, high, content dirty, history dirty, active transaction flag |
| 6–8 | Current cursor x, y, viewport top |
| 9–14 | Current node index plus one (0 virtual root), node count, cap, selected redo child ordinal (one-based, zero if none), redo child count, active replacement count |
| 15–18 | Four scalar mark positions, absent = 4294967295 |
| 19–22 | Current history revision, saved history revision, next history revision, checkpoint present flag |
| 23–25 | Number of concrete edit triples, number of node records, live byte length on wire |
| 26–28 | Elapsed nanoseconds low and high, live dynamic history bytes (exclude checkpoint, document storage, fixed owner and temporary I/O, include all retained capacity and edit payloads). Rust reports zero allocation bytes. |

Emit concrete (start,end,inserted scalar count) triples for op 2 and replay only. Each node in commit order contributes 12 words: parent index plus one (0 root), selected child ordinal, before and after history revisions, label, before cursor triple, after cursor triple and number of replacements. No children means selected ordinal zero. Child order follows commit order. Mode 0 or inspect emits all nodes and full live bytes. Other mode 1 records emit zero node records and zero text bytes. Include triples in both modes. Never omit diagnostic words.
