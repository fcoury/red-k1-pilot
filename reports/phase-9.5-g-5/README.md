# Phase 9.5G.5 · Viewport and indentation guides

**The original Red indentation guide plugin runs in the focused K1 pane.** [Open the demo](../../README.md#try-the-indentation-guides) and press `5j` to see the active scope change. Use `:ThemeBrowser`, Down and Escape to preview the light palette. Try `G`, `gg` and numbered jumps. The previous counted wrapped movement difference (`50j` then `130l`) now matches Red.

## Permission and lifetime

- **Opt in to one trusted Lua script.** The [CLI guide](../../src/cli/README.md#viewport-permission) explains `--grant-viewport OWNER`. The plugin sees logical lines from the focused pane on activation and event delivery. This includes unsaved text and clipped portions of those lines. A script can remember what it read. Ordinary listeners and agent calls do not inherit this grant.
- **Keep effects separate from edits.** The unchanged script computes the guides. The [worker](../../native/plugins/src/viewport.rs) stages named layers. The [host](../../src/plugins/guides.k1) checks the full reply and copies accepted text into a drawing arena. The [grid](../../src/ui/render.k1) paints only spaces and vertical guide marks in leading whitespace. The limits are 32 namespaces, 512 entries and 64 KiB of decoration text.
- **Discard stale results.** A drawing belongs to a request, worker generation and view. Switching away and back cannot revive a delayed result. Failed reloads keep the existing owner. A successful reload of the granted path replaces it. Unload and worker death remove the drawing.

## Comparison and review

The previous checkpoint was `c3673a9`. [The witnesses](../../phase95g5/baseline.json) at `23f4ee7` were frozen before translation on Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Debug and optimized originals agreed in two runs per profile, in fresh homes. The comparator rejected ten altered observations and detected a modified guest with incorrect priority. The original terminal uses a byte-identical copy of the plugin under a local alias to keep other built-ins off.

Two readers independently tested draft `cf2860d`, then reproduced each other's findings against both profiles. [One repair round](../../phase95g5/review.md) fixed lost guides on reload and Save As, blank theme previews, counted jump placement and empty rows after a wrapped jump to the last line. The repaired candidate is `1de84b327b1fe0a281c280d22a91c8535a76aaff`. All 321 scored inputs matched that commit. See [how to reproduce](../../migration/README.md#phase-95g5-checks) and the [run notes](../../migration/phase95/runs/11.md).

## Results

| Check | Result |
| --- | --- |
| [Frozen comparisons](verified.json) | 18 public and 24 reserved journeys in each of four editor builds. All 168 matched with zero failures and skips. Checked rows, positions, colors, emphasis, file, dirty state, mode and disk bytes. |
| [Extra comparisons](regressions.json) | 19 matched journeys per build with both Rust profiles. The [wrapped jump](wrapped-center.json) below is an additional known difference. |
| [Event traces](events.json) | Nine observations per build, including ordered restore, scrolling, resize, file switch, theme preview, cancellation and selection. Projections are listed below. |
| [Live checks](live.json) | 24 per build, including real theme preview, restore, guide replacement, document isolation, stale or forged messages, invalid marks, worker death and the disposable demo. |
| [Worker checks](channel.json) | Eight guest outcomes and five original color comparisons per profile. |
| [Health](health.json) | 19 CLI, 11 file and settings guards and eight PTY checks per build. The offline clean build passed. Seven [invalid grant invocations](cli-grants.json) failed as expected in each build. |
| [Earlier results](earlier.json) | Pinned Rust baseline, history, keyboard, rendering, files, language tools and earlier plugin batches through G.4. |
| [Motion](motion.json) | Ordinary p95 0.368 ms with all 320 callbacks in order. With guides, cursor p95 0.213 ms and guide repaint p95 1.435 ms. Both workloads ran at 60 Hz and excluded 20 warmups. |

Debug, release and K1 sanitizer builds each passed 49 static and 226 runtime tests. Clang ASan instrumented 902 K1 functions and the native port. Both worker profiles passed 40 tests each. Both text bridge profiles passed four. The macOS editor leak check reported zero leaked bytes after six guide reloads, unload and normal exit. The terminal flags were restored. The installed pair matched the verified release binaries and passed the live suite. The [supplementary probes](probes.py) also checked that an [agent invocation](agent-grants.json) cannot access the listener’s private state or viewport. Repeat them with `env -u NO_COLOR python3 -B reports/phase-9.5-g-5/probes.py` after the public checks.

**Timing note.** Three extra runs on a busy host sampled the Rust debug terminal before the count, final jump or horizontal motion became visible. In [separate probes](loaded-jump.json), waiting for the cursor to reach 51:1 took 143–741 ms on that profile. The [repeat](jump-timing.json) measured 117–206 ms. All 24 probes reached 51:1, 51:131 and 49:131 in order. A serial comparison and the subsequent unchanged full check passed. An older G.3 restore probe also sampled an empty startup view under load. The unchanged rerun passed all 30 cases on all four builds. The frozen public and reserved comparisons did not require a retry. Run the terminal suites serially on a busy machine.

## Remaining differences

- **Wrapped `16G`.** For 30 long indented lines, both editors show lines 9–16. Rust initially paints 12 normal guides, K1 paints all 22 with the active scope. Moving one line down brings them back into agreement. K1 also still resets the cursor on `:e!` after movement. These observations stay separate from the matching comparison totals.
- **Event semantics.** Red can emit the same cursor and viewport pair twice on `:bn` and retain the old snapshot after resize. K1 publishes one transition and uses the new size. Theme selection is session-only in K1. The modal preview immediately projects the two guide colors. Queued callbacks run after dismissal. The [raw traces](events.json) retain the original values.
- **Scope.** Only the focused pane and whitespace guide marks are covered. General overlays, other decorations, full theme data and per-language settings remain open. The ungranted [worker diagnostic](diagnostics.json) has no viewport. The [actual workflow check](inventory.json) grants one to `indent_guides`. Both original profiles passed the 39 bundled tests.
- **Compatibility.** Five of 13 bundled workflows now run. Eight still have blockers. Of 258 host entries, 129 have partial evidence and 129 remain open. None has full cross-engine acceptance. The [Phase 9.5 gate](../../ROADMAP.md#phase-95-acceptance) and authorized live provider checks remain outstanding.
- **Rollback.** Unload the plugin with `:plugin-unload indent_guides` or omit the plugin and its grant on the next launch. To revert the editor, restore both G.4 executables from the saved pair or build them from `phase-9.5-g-4`. No document or session conversion is required.
