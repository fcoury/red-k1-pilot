# Phase 4 history

Run from this directory with the pinned K1 compiler. The executable reads
the [Phase 4 protocol](../../phase4/contract.md) on stdin and writes replies
on stdout. The driver assumes a little-endian host.

```fish
env -u NO_COLOR k1 test . --debug
env -u NO_COLOR k1 test . --optimize
env -u NO_COLOR k1 test . --debug --sanitize
env -u NO_COLOR k1 build . --optimize
```

## API and ownership

- Start with a zeroed `session`, register `defer host.release()`, then call
  `reset`. The driver validates framing, UTF-8, slots and limits before
  dispatch. It owns request bytes and the per-action list of applied edits.
- `begin`, `replace` and `commit` record one transaction. `replace` accepts
  absolute scalar offsets. It expands a split CRLF before copying both
  images. Adjacent insertions grow the last image. Rejected requests leave
  the pending transaction intact.
- `replay` borrows images from the selected transaction until replay ends.
  It uses recorded scalar offsets, including offsets inside a newly formed
  CRLF. Every edit reaches Phase 3 `document.replace`. The session moves
  marks in edit order and restores the host's opaque grapheme cursor last.
- The tree owns pending and committed images. Commit transfers ownership.
  Node references are one-based, with zero for the virtual root. Commit
  order determines child order. Pruning moves retained transactions and
  frees the rest. Node views expire on growth, pruning, restore or reset.
- `capture` deep-copies the tree, finalizes its pending transaction and
  copies the live bytes. A dirty checkpoint also owns the saved bytes.
  `restore` copies the tree again. For dirty text it resets to the saved
  baseline one wrapping revision earlier, then replaces the entire text
  before restoring marks. Repeated restores preserve the checkpoint.
  Overwrite, drop, reset and exit release it.

## Diagnostics

`tree.retained-bytes()` sums allocated node and edit list capacities,
exact preimage bytes and replacement byte capacities, including pending
edits. It excludes the fixed owner, allocator overhead, document,
checkpoint and temporary I/O. It measures retained capacity after each
action. The clock covers dispatch through replay, mark, dirty and cursor
updates. Input validation, capacity accounting and reply encoding run
outside the timed interval.
