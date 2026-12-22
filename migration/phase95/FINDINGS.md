# Findings

## Batch A

Two readers independently checked `9ecc68e` and then reproduced each other's cases against both Rust and K1 profiles. They confirmed two differences. Neither finding was refuted. Use [the review suite](../../phase95/regressions.py) to replay the 29 cases, including control inputs.

- **CRLF joins in an edit batch.** Both readers found that inserting LF after CR can change the position of a later replacement in the same transaction. One demonstrated that a replacement previously identical to its source can become a change. The other showed the inverse and the revision impact of merging adjacent insertions. Validate ranges and expected text against the original, then account for newly joined terminators while preparing the reverse application order. Determine unchanged edits and intermediate size limits at that point. Compare revision counts after both apply and undo.
- **Equivalent active paths.** The behavior reader demonstrated that Red accepts `t/../doc.md` even when directory `t` is missing. The ownership reader confirmed it for undo too. Compare document names lexically against the active path. The save path and its symlink restrictions remain separate.

The coordinator also measured a 512-byte transfer per nonblocking poll on the test Mac. A 512 KiB snapshot timed out. Local Unix streams with bounded buffers moved the full fixture in about 27 ms in the diagnostic run. The regular timeout stayed at three seconds. The [boundary check](../../phase95/live.py) verifies that an oversized edit fails without modifying the original. Earlier formatter and language server checks exercise the same transport.

The Phase 5 check correctly rejected the new history implementation under its original hash. [The versioned mapping](../../phase95/history.json) names both hashes. Only the implementation digest for transaction metadata changes. Keep the original corpora, field comparisons and the other lower-layer dependencies immutable.

The current worker rejects some malformed options as handled errors where Rust may ignore an extra field or abort the command. Exact malformed-input behavior, nonactive paths and other guest entry points remain Phase 9.5 compatibility work.
