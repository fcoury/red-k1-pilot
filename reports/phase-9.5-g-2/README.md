# Phase 9.5G.2 · Document search

**The shipped `cool_search.lua` runs unchanged.** In Vim mode, try [search inside a buffer](../../README.md#search-inside-a-buffer). Use `/`, `?` or `*` to search, `n` and `N` to repeat, and `:noh` to hide highlights. With the plugin enabled, ordinary motion or Insert clears the highlights. Repeating the search shows them again. With the plugin disabled the highlights persist until explicitly cleared.

## Where the behavior lives

1. [The workspace](../../src/cli/search.k1) owns the original view, current draft, previous term, direction and highlight visibility. Each new preview starts from the original position. [The draft editor](../../src/cli/search-input.k1) moves the caret by grapheme and handles insertion, paste and Backspace.
2. [The temporary text bridge](../../native/search.rs) returns nonempty byte ranges from the same case-sensitive regex engine as the pinned editor. [K1 navigation](../../src/editor/search.k1) maps those offsets to the current buffer and caches them by document identity, revision and pattern. Reload discards stale offsets. [The renderer](../../src/ui/render.k1) paints the focused pane only.
3. [Plugin delivery](../../src/plugins/search.k1) emits a highlight event on successful navigation. A callback can ask K1 to suppress the highlight. The request has no text-editing permission. The editor checks which search produced the request, including when a draft is open.
4. The [guest adapter](../../native/plugins/src/bindings.lua) exposes the display action to ordinary Lua commands and listeners. Red includes the term in both search events. K1 sends it only to the exact owner named by `--grant-search OWNER`. The default protects text derived from the current word. The bundled plugin does not need this grant.

## Comparison and review

The previous pair at `78c017b` rejected the first search subscription. The [frozen witnesses](../../phase95g2/baseline.json) at `a03ce79` used Rust Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Debug and optimized profiles agreed twice in isolated terminals. The comparison rejected ten injected faults and an altered copy of the plugin that cleared highlights during navigation. The actual trials copied the original bytes.

Two independent readers challenged `0121721` and reproduced each other's findings in both profiles. A numeric count could let search input reach the document. A quick cancellation could leave highlights stuck. Other findings concerned a draft caret, changed reload, rapid Insert and repeated clear events. The coordinator identified costly repeated regex scans. [One repair round](../../migration/phase95/FINDINGS.md#batch-g2) produced `1681eab`. The older keyboard adapter needed a [separate mode tag](../../migration/drivers/keyboard/driver.k1#L19) at `17c6234`. The frozen historical expectations stayed intact.

## Verification

All 263 scored inputs matched `17c6234f879cc7733cff64752a5cd6274b89d246`. [Reproduction commands](../../migration/README.md#phase-95g2-checks) and [run notes](../../migration/phase95/runs/8.md) describe the setup, independent checks and limits.

| Check | Observed result |
| --- | --- |
| [Terminal comparison](verified.json) | All 18 public and 24 held-out journeys matched in each of four builds. Compared actual match colors, visible text, query, mode, cursor, active buffer, errors, dirty state and saved bytes. |
| [Additional comparisons](regressions.json) | 33 per build against both Rust profiles, including rapid input, counts, Unicode, changed reload and draft editing. |
| [Event order](events.json) | Ten traces per build matched the original. Includes source, stored direction, authorized term, cancelled preview, counted movement and consecutive clears. |
| [Worker messages](channel.json) | Both workers matched Red on 14 callback sequences. Rejected incorrect reply IDs, call numbers and extra fields. |
| [Integration](live.json) | Eight checks per build. Covered allowed and ungranted observers, command and agent separation, paste, regex error and budget recovery, owner replacement, changed buffers, stale clears and drafts. |
| [Editor health](health.json) | 19 command-line, 11 file and configuration guard and eight direct terminal checks per build. A clean offline build passed the same groups. |
| [Earlier workloads](earlier.json) | Rust baseline, history, keyboard, rendering, file, language, host, package, service, dialog, agent and bundled picker suites passed. |
| [Latency](motion.json) | Editor median 0.242 ms and p95 0.387 ms. Repeating a search with 10,000 matches measured 0.218 ms median and 4.770 ms p95. Both met the 16 ms target. |

The ordinary motion run delivered 320 callbacks in order. The repeat run checked 120 cursor destinations with the unchanged plugin active. Both ran at 60 Hz and discarded the first 20 samples. The editor-only macOS leak probe found zero leaked bytes and restored the terminal after six search, navigation, cancellation, clear and plugin reload cycles.

Debug, optimized and K1 sanitizer builds each passed 42 static and 192 runtime tests. The separate Clang ASan build instrumented 823 K1 functions and the native port. Both worker profiles passed 35 tests each. The text bridge passed four tests in each profile. No required comparison failed or was skipped. The installed binaries matched the verified hashes.

## Remaining plugin work

The [inventory](inventory.json) revisits all 13 shipped plugins. The two G.1 pickers and `cool_search` now run their scoped workflows. Nine still fail registration on unsupported subscriptions. Session restore registers and then fails on startup. [The diagnostic worker](diagnostics.json) and [original blocker table](../phase-9.5-g-1/README.md) identify those dependencies. The earlier expectation that `cool_search` would fail was replaced with a successful search, clear and repeat. The other 12 outcomes remain unchanged.

[The register](../../migration/phase95/coverage.tsv) contains 120 partial entries and 138 open ones. This includes three newly partial search entries. Full cross-engine acceptance, more bundled workflows and separately authorized live agent verification are outstanding. [G.3](../../migration/phase95/PLAN.md#follow-up-from-run-8) should start with the ready handler for session restore.

## Limits and rollback

- This slice covers Vim document search with the default settings. Operator searches, prompt history, Helix search, substitution and configurable matching remain open. Workspace `:grep` still searches saved files.
- The pattern limit is 4,096 bytes. Input files are limited to 512 KiB. The 250 ms soft budget checks groups of matches. It cannot preempt one regex operation. The [roadmap](../../ROADMAP.md) records the new dependency and removal criteria.
- K1 can expand up to 256 counted steps for individual notifications and keyword extraction. Larger counts use modular navigation with the last term. Very large mixed-word `*` counts may differ from Red. The [Insert handoff](../../phase95g2/review.md) allows up to 30 ms for a pending listener. A late reply cannot retroactively move a user's cursor.
- Restore both executables from `phase-9.5-g-1` and remove the search plugin and grant to roll back. The feature stores no search history or configuration on disk.
