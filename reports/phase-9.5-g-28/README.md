# Phase 9.5G.28 · Search hidden project files and reset filters

**Proceed with G.28. Keep Phase 9.5 open.** In Find in Files, Alt-H switches hidden files on or off. F6 restores regex and hides dotfiles. The [temporary example](../../README.md#search-hidden-project-files) shows three regex matches, two literal matches, then zero after reset.

## Permission and ownership

1. **Authorize one command.** [Startup](../../src/main.k1) requires `--grant-project-hidden OWNER/COMMAND` to match the project search grant. Hidden content may include credentials. The trusted script can see matching paths and lines. Opening a file, splitting, exporting and Alt-R each require their own permission.
2. **Confirm the action.** [The picker](../../src/plugins/project-picker.k1) clears stale rows and [queues filter changes](../../src/plugins/project-hidden.k1). The [worker](../../native/plugins/src/project_search.lua) invokes the original [Lua callback](../../reference/plugins/project_search.lua#L245) and checks its proposed filters, badges and search. K1 verifies identity, sequence, request, query and flags before publishing or persisting. A nonempty filter change searches immediately. An empty prompt needs no scan.
3. **Keep preferences separate.** [Storage](../../src/plugins/project-toggle.k1) writes only confirmed fields. A matching command marker and a new grant are both required to restore hidden access. F6 restores both fields even with a masked literal preference. An in-flight cancellation cannot save. A confirmed change survives dismissal.
4. **Check every destination.** [The scanner](../../src/platform/walk.c) rejects metadata, links, ignored files, private state and configuration by path and identity. [Opening a match](../../src/plugins/project-open.k1) rechecks rules, contents and identity. Changing the filter retires any [exported hidden results](../../src/plugins/project-panel.k1).

## Review and repairs

The [comparison contract](../../phase95g28/contract.md) and [protocol](../../phase95g28/abi.md) were frozen at `8d181d8`. Debug and optimized Red at `705bf1bd` matched twice per profile. The comparator rejected 23 injected faults and a guest that never enabled hidden files. Two reviewers examined `cb0f39c` independently, checked each other's findings and repeated their probes after repair.

| Reproducer | Observed problem and repair |
| --- | --- |
| Save literal mode, omit Alt-R permission and press Alt-H. | The draft replaced the saved mode with the effective regex default. `f9b3a25` merges only changed fields. Rapid F6 then Alt-H still resets regex. |
| Exclude `child.txt` in a parent `.ignore` and negate it in a nested `.gitignore`. | Rust showed zero matches. K1 showed four and could open the file. The scanner now ranks sources, preserves later overrides within the same source and reads nested Git exclusions. |
| Start a rule file with a UTF-8 byte order mark. | K1 missed the first exclusion. The first repair recognized the mark everywhere, which could activate negations for legacy callers. The final repair enables it only for project searches. Independent probes covered ordinary listing and `:grep`. |

An early extra query matched both the source and the hidden file. Rust publishes [parallel batches](../../reference/src/workspace_paths.rs#L205). The two editors can select different files first. The [multi-file check](../../phase95g28/review_visibility.py) requires all five matches and selection of the first displayed row. Ordered regressions use one matching file. The initial pending-first test had no initial hit, so it now starts with a visible hidden match and turns it off while the callback waits. The first worker probe treated an empty effects list on an error as a failure. It now accepts either error encoding and rejects any actual effect. The first leak run waited for an unchanged filename that the renderer correctly skipped. The harness now waits for the restored editor cursor. The frozen fixtures stayed unchanged.

## Verification

All 759 inputs matched Git candidate `ade31d0f00c703afb86b3739f26a47f7bf1214de` before reserved scoring. See [run 34](../../migration/phase95/runs/34.md) for hashes and [reproduction commands](../../migration/README.md#phase-95g28-checks). No G.28 cases were skipped.

| Check | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | 24 public and 16 reserved per K1 build. All 160 passed across debug, release, sanitizer and ASan. |
| [Extra comparisons](regressions.json) | 32 per Rust profile and K1 build. Includes Unicode prefixes, byte positions, nested paths, regex punctuation and recall. |
| [Review](review.json) | 17 controls per Rust profile and 62 checks per K1 build. Includes restart, private files, permissions, hidden result panels and replaced targets. |
| [Live interactions](live.json) | 79 per K1 build and again on the installed pair. Includes forged, delayed, interrupted and stale replies, rapid changes and storage conflicts. |
| [Worker](channel.json) | Both worker profiles rejected 52 invalid exchanges each. Exercised the original Lua actions, first match, selection and cancellation. |
| [Terminal](terminal.json) | 12 per build including plain and extended keys, opening, reset and signal cleanup. |
| [Health](health.json) | CLI, file and configuration guards and direct terminal checks on each build. A clean offline build also passed. |
| [Earlier suites](earlier.json) | Four 30-case Rust runs, history, keyboard, rendering, language services and plugin batches through G.27. |
| [Timing](motion.json) | Cursor p95 0.380 ms. Query echo p95 0.134 ms. Initial search 111.9 ms including debounce. Alt-H to three results p95 5.161 ms. F6 to zero results p95 3.598 ms. |

The 16 ms limit applies to ordinary motion over 320 ordered callbacks at 60 Hz. The harness also sent 120 query edits at 60 Hz. Each excludes 20 warmups. Each filter measurement uses the last 20 of 25 samples. The [CPU sample](cpu.json) showed 72% and 77% idle before measurement and 60–84% during the run.

Debug, release and sanitizer builds passed 100 static and 467 runtime checks each. ASan instrumented 1,292 functions. Both worker profiles passed 73 tests apiece. [Native policy probes](../../phase95g28/port_visibility.py) passed in debug, optimized and address plus undefined behavior sanitizer builds. The [leak check](leaks.py) exercised six search, reset and reload cycles. macOS reported zero leaks and zero leaked bytes.

## Earlier suite retries

Source checks rejected preliminary outputs when repairs changed the scanner during verification. The coordinator discarded those results and rebuilt from the corrected source. Of 163 scheduled checks, 155 passed on the initial run. Six needed investigation and two follow-on scripts ran separately. Five of those six passed unchanged with less concurrency. The sixth is the intentional G.19 privacy change below.

- **G.19 configuration alias.** The original review waits for one row pointing to the active configuration before testing that Enter refuses it. The G.27 release reproduced that behavior. Under the [G.28 protocol](../../phase95g28/abi.md) each build showed zero rows for the same query and Enter left the picker open. The [versioned replay](prior_open.py) checks the stricter result, unchanged file and history, and reruns all 26 other cases, including a path that becomes private after publication. The G.19 files remain unchanged. Its 28 extra comparisons also passed.
- **G.15 split breadcrumbs.** Debug and release Rust captured different frames for `hide-file`, then `split-eof`. A focused Rust debug probe showed the first text row at 394 ms and its breadcrumb at 666 ms. Unchanged frames 70 ms apart could precede the final update. The full repeat passed all 37 comparisons in both Rust profiles and all K1 builds.
- **G.12 and G.13 breadcrumbs.** Rust debug received cleanup input in Insert mode in `notes.md`. The two Rust profiles also disagreed on the first `late` symbol frame. Both suites passed on repeat.
- **G.25 and G.27 panels.** The Rust terminal missed the command prompt during activation. The wheel return check saw a partial scroll. Both passed on repeat. All 32 follow-on wheel comparisons also passed.

## Limits and rollback

- **Scope.** The native ignore reader handles a subset of Git patterns. No global Git configuration or external ignore files are read. K1 conservatively excludes mixed-case variants of `.git` and `.bare` even where Rust would search them. Alt-I, link following and session restoration for these filters remain outside G.28. A long regex diagnostic can displace the badges.
- **Inherited difference.** In the G.5 wrapped-center check Rust and K1 still draw different numbers of indentation guides (12 versus 22). No G.28 change affects this rendering path.
- **Compatibility.** [Ten of 13 bundled workflows](inventory.json) have working examples. Agent, Git and neotree still fail to load. [Diagnostic results](diagnostics.json) are separate from terminal behavior. The register has 151 partial and 107 open entries. No full verification or cutover.
- **Rollback.** Remove the visibility grant to mask hidden search. With shared plugin state, use F6 before downgrading or keep the older state file separate. G.27 rejects a stored true hidden flag. Rebuild both binaries from `phase-9.5-g-27` together. Preserve private preferences and avoid switching versions during a write.
