# Phase 9.5G.7 · Document symbols

**Red's original Lua document symbol picker works in K1.** [Try the local demo](../../README.md#navigate-to-a-document-symbol). Type `:LspDocumentSymbols`, filter by `distance` and press Enter. The demo jumps to the function on line 15. Reopen the picker to preview other entries or press Escape to cancel.

## What the grant permits

- **One command, one document.** The [symbol grant](../../src/cli/README.md#document-symbol-permission) binds one command to an explicit Lua startup file. The command receives the active file's symbol metadata. The server already receives the document, including unsaved edits. The grant alone cannot request arbitrary document text, mutate buffers, open another file, read progress or authorize an agent.
- **One validated selection.** [Normalization](../../src/language/symbols.k1) flattens children in preorder, checks same-document locations and validates UTF-16 ranges. The [picker](../../src/plugins/symbol-picker.k1) verifies the displayed targets and consumes the actual selected row once. The editor translates the location to a grapheme cursor. A symbol after an emoji can display 9:7 and land at 9:6.
- **Keep the editor responsive.** A [pending request](../../src/plugins/symbol-flow.k1) identifies the owner, command, nested call, buffer, revision, URI and epoch. Escape, replacement, departure or a document edit prevents a stale response from opening a picker. An already validated picker remains usable after the server disconnects if its document is still current.

## Comparison and review

The previous checkpoint was `7105bbb`. The [frozen comparison](../../phase95g7/baseline.json) at `104cd5c` used Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. The pinned Rust CLIs each ran twice with the original script under a local alias and a private stdio server. Both profiles agreed. Nine altered observations and a plugin mutation targeting the wrong line were detected.

Two readers independently challenged draft `c95c389` and tested each other's cases. The coordinator reproduced the [findings](../../phase95g7/review.md). One repair round fixed wrong first matches, noncanonical and quoted icon settings, icon clipping, multiline and long details, visible row count, a trailing empty line and disconnection after validation. The [score-only K1 implementation](../../src/plugins/symbol-score.k1) adapts SkimMatcherV2 from fuzzy-matcher 0.3.7 under the [MIT license](../../native/FUZZY-MATCHER-LICENSE).

## Results

All 363 scored inputs matched `3aff92e1c413304988261cc50e7cf3018243bdb1`. See [reproduction commands](../../migration/README.md#phase-95g7-checks) and [run 13](../../migration/phase95/runs/13.md).

| Check | Result |
| --- | --- |
| [Frozen comparison](verified.json) | 14 public and 16 reserved journeys per build. All 120 matched with zero failures and skips. Compared rows, selection, glyphs, location, preview text, cursor, file, mode, dirty state and unchanged bytes. |
| [Additional journeys](regressions.json) | 55 per build against both Rust profiles, including 24 generated ranking comparisons, duplicate names, icon settings, tree filtering, CRLF and Unicode. |
| [Error messages](errors.json) | Four exact results per build for a server error, malformed result, missing name and invalid kind. |
| [Edge cases](edges.json) | Both originals and four K1 builds navigated after a disconnection and clamped a final empty line to an editable position. |
| [Native probes](live.json) | 37 per build covering capabilities, grants, timeout, interruption, stale and forged selections, unsaved text, limits, reload and the interactive demo. |
| [Worker protocol](channel.json) | 15 checks in each profile including callback correlation, cancellation, duplicate labels, icon selection and invalid replies. |
| [Editor health](health.json) | 19 CLI, 11 file and configuration guards and eight direct PTY checks per build. The clean offline build also passed. |
| [Earlier checks](earlier.json) | Pinned Rust baseline, history, keyboard, rendering, language and previous plugin batches through G.6. |
| [Motion](motion.json) | Cursor response p95 8.130 ms with 320 ordered callbacks. With a request pending, p95 0.927 ms over 120 movements before canceling the correct request. Both ran at 60 Hz with 20 warmups. |

Debug, release and K1 sanitizer builds each passed 55 static and 243 runtime tests. Clang ASan instrumented 953 K1 functions and the native port. Each Lua/Husk worker profile passed 45 tests and each Unicode bridge profile passed four. The macOS editor leak check reported zero leaked bytes after six selections, reloads and unload. The local release pair matched the scored binaries and passed all 37 native probes.

The [supplemental coexistence check](coexistence.py) loaded the original indentation guides, fidget and document symbol scripts in the same terminal with separate permissions. All four builds jumped to the selected row, retained the guides and displayed completion after the dialog closed. Run `env -u NO_COLOR python3 -B reports/phase-9.5-g-7/coexistence.py` with the verified receipt.

**Motion variation.** The first ordinary run had two of 300 measured movements above 16 ms. The acceptance threshold applies to p95. The [interleaved reruns](compare-motion.json) measured 6.848 and 12.136 ms at p95 on G.6 and 5.128 and 9.277 ms on G.7. All four passed. Both versions varied too much to infer a speed change. The [comparison script](compare_motion.py) uses the saved G.6 pair and the verified G.7 pair.

## Limits and rollback

- **Scope.** The picker supports a single active file and up to 64 entries including children. A larger result fails explicitly. Incremental batches, workspace symbol search and references remain open. Paths in flat results must match the current URI. The pilot rejects unsafe text and invalid UTF-16 positions.
- **Presentation.** K1 retains its own dialog and one-line preview. The comparison ignores chrome, alignment whitespace, extra preview lines and color. The supported TOML subset covers icon enablement and overrides for recognized symbol kinds.
- **Behavior.** K1 suppresses late results after cancellation or departure, including when the file becomes active again. The original can still display these results. The original's workspace and reference commands register alongside the document command but are outside this workflow.
- **Compatibility.** Seven of 13 [bundled workflows](inventory.json) now run. Six remain blocked. The [ungranted registration diagnostic](diagnostics.json) lacks symbol settings. The terminal check grants the command explicitly. Both Rust profiles passed all 39 shipped plugin tests. There are 134 partial and 124 open host API rows. No row has full cross-engine verification. The [milestone](../../ROADMAP.md#phase-95-acceptance) and separately authorized live provider tests remain open.
- **Rollback.** Unload `lsp_symbols` and omit the script and grant at the next launch. To restore G.6, use both saved executables or rebuild both from `phase-9.5-g-6`. Document and session files require no conversion.
