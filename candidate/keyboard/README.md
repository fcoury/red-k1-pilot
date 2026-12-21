# Phase 5 keyboard dispatcher

This executable implements the [bounded keyboard trial](../../phase5/contract.md).
It reads normalized key presses on stdin and writes one binary state per key
plus the initial state. It has no configuration, clipboard, file or service
integration. The only native dependency beyond K1 is the existing Phase 2
Unicode archive under `candidate/text/libs`.

From the pilot root, with that archive staged by the coordinator, run

```fish
env -u NO_COLOR k1 test candidate/keyboard --debug
env -u NO_COLOR k1 test candidate/keyboard --optimize
env -u NO_COLOR k1 test candidate/keyboard --debug --sanitize
env -u NO_COLOR k1 build candidate/keyboard --optimize
```

The tests include three static checks. All eleven run natively. The eight
native-only tests invoke grapheme segmentation through the archive.

## State and ownership

- [driver.k1](driver.k1) reads little-endian words into aligned buffers.
  It checks the complete scenario before its first response, including EOF
  for the last one. A failure may leave the batch count and earlier replies
  on stdout. Only dispatch and synchronous state changes enter the timer.
- [editor.k1](editor.k1) starts one Phase 4 session per scenario. Both
  models use its cursor, transactions, replacements and history replay.
  The Phase 3 document owns all text. Enclosing calls release the session,
  revision arena, key lists, selection metadata and register buffers on
  every return path. Each dispatch restores its own scratch mark.
- [positions.k1](positions.k1) copies the live chunks into the revision
  arena and delegates segmentation to Phase 2. Cluster views, byte slices
  and line indexes expire on the next successful edit, replay or release.
  Rebuilding takes linear time and space in the current text. Motion reuses
  this snapshot. Vertical motion uses display cells and four-cell tab stops.
  The adapter converts half-open grapheme boundaries to absolute scalars at
  the history boundary and for Helix output.
- [vim.k1](vim.k1) holds counts, operator and register prefixes, insert
  state, the last completed change and macro keys. [motions.k1](motions.k1)
  resolves each motion against the live revision, including a repeated
  operator. Dot retains commands and owned key lists. Macro replay borrows
  the recorded keys while recording controls are disabled. Each key
  re-enters dispatch. The first edit opens the group and the last edit sets
  its redo cursor, even when the macro ends with a motion.
- [helix.k1](helix.k1) owns one directional selection and its two snapshots
  per committed node. Node numbers remain stable because the history cap
  covers all physical and expanded keys in this trial. The selection data
  contains only grapheme offsets. The session owns the undo tree and text
  images. Both models copy register text before an edit can invalidate it.

## Compatibility and limits

- Red's `InsertNewLine` in `src/editor.rs` replaces the source line without
  its terminator. Treating it as a pure insertion changes replay revisions.
  The test `replays-a-line-split-as-a-distinct-replacement` checks this.
- Red's `commit_transaction` in `src/editor.rs` groups successive macro
  edits. `groups-counted-macro-edits-and-preserves-trailing-motion` checks
  grouping and cursor restoration. A wider composition has a known
  difference. On `abc`, play `qaA!<Esc>q2@a`, undo and redo. Both editors
  restore the same text, cursor and history node. Phase 4 coalesces adjacent
  pure inserts across the two appends, yielding revisions 4 and 5 where Red
  reports 5 and 7. Matching those revisions requires a way to preserve inner
  edit boundaries in a grouped transaction.
- Red's `restore_felix_history` in `src/editor/felix.rs` restores direction
  as well as the range. `restores-helix-boundaries-on-each-branch` covers a
  joined grapheme and a new edit after undo.
- Counts saturate at 65535. A scenario admits up to 10000 expanded keys
  across dot, counted insertion and macro replay. A repeated paste checks
  the remaining document budget before allocating. Phase 4 enforces the
  512 KiB document limit on every replacement.
- This slice covers the trial's key families. Unsupported commands can be
  ignored or report an error. It excludes nested macro playback, text
  objects, multiple selections, syntax-aware insertion and full Vim or
  Helix conformance. Word motion uses ASCII classes and selected Unicode
  space and symbol ranges. Grapheme boundaries use the complete Phase 2
  segmenter. Text wrapping and visual-row navigation remain outside scope.
