# Findings

## Batch B

Two readers independently reviewed `b5640de` and then ran each other's reproductions. Both profiles agreed on the following differences. See [the additional 28 journeys](../../phase95b/regressions_b.py).

- **Callback scheduling and arguments.** The ownership reader showed that deferring all callbacks until the handler returned could edit the wrong file. Red captures a blocking query's answer, runs previously queued callbacks and then resumes the caller. A nested blocking query queues the suspended callback in the same order. A callback receives its raw payload and numeric request ID, including when the lookup fails. The optional worker now uses a private coroutine queue. The test checks the text in both open buffers and the selected file after the callback.
- **Cursor origin and scrolling.** The behavior reader found that `vx` followed the caret instead of the content origin. Setting the cursor also applied normal scroll margins in cases where Red scrolls minimally or centers a jump. The fix uses the pane gutter and explicit positioning rules. The agreed out-of-range line clamp remains in place even where the original fixture can expose a trailing empty line.
- **Text width and row endings.** A ligature spanning two graphemes can occupy one cell. The temporary Unicode bridge now measures the whole string with the pinned width library and applies Red's separate rule for controls. Viewport text preserves Unicode line separators and trims only CR and LF.

Both readers checked the other set of findings. The suspected discrepancy in a long event message came from terminal clipping. The event comparison uses short summaries from the actual Lua listeners. Branch ancestry, history ownership and the inactive-buffer controls matched. No change was made to any frozen expected result.

Apple Clang 21 rejected the single-pointer lifetime markers emitted by K1's LLVM. For independent ASan assembly the helper supplies the legacy unknown-size operand and preserves the pointer and lifetime markers. An earlier-suite run detected source drift during the repairs. Its partial results were discarded.

## Batch A

Two readers independently checked `9ecc68e` and then reproduced each other's cases against both Rust and K1 profiles. They confirmed two differences. Neither finding was refuted. Use [the review suite](../../phase95/regressions.py) to replay the 29 cases, including control inputs.

- **CRLF joins in an edit batch.** Both readers found that inserting LF after CR can change the position of a later replacement in the same transaction. One demonstrated that a replacement previously identical to its source can become a change. The other showed the inverse and the revision impact of merging adjacent insertions. Validate ranges and expected text against the original, then account for newly joined terminators while preparing the reverse application order. Determine unchanged edits and intermediate size limits at that point. Compare revision counts after both apply and undo.
- **Equivalent active paths.** The behavior reader demonstrated that Red accepts `t/../doc.md` even when directory `t` is missing. The ownership reader confirmed it for undo too. Compare document names lexically against the active path. The save path and its symlink restrictions remain separate.

The coordinator also measured a 512-byte transfer per nonblocking poll on the test Mac. A 512 KiB snapshot timed out. Local Unix streams with bounded buffers moved the full fixture in about 27 ms in the diagnostic run. The regular timeout stayed at three seconds. The [boundary check](../../phase95/live.py) verifies that an oversized edit fails without modifying the original. Earlier formatter and language server checks exercise the same transport.

The Phase 5 check correctly rejected the new history implementation under its original hash. [The versioned mapping](../../phase95/history.json) names both hashes. Only the implementation digest for transaction metadata changes. Keep the original corpora, field comparisons and the other lower-layer dependencies immutable.

The current worker rejects some malformed options as handled errors where Rust may ignore an extra field or abort the command. Exact malformed-input behavior, nonactive paths and other guest entry points remain Phase 9.5 compatibility work.
