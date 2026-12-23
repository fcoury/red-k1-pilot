# Phase 9.5G.6 · Language server progress

**Red's unchanged `fidget.lua` now displays live work-done progress in K1.** [Try the demo](../../README.md#watch-language-server-progress). Its local stdio server simulates two overlapping jobs. Move through the document and resize while the spinner runs. Watch the completion mark and delayed removal, then use `:q` to quit.

## What runs where

- **K1 handles the language server.** The [client](../../src/language/server.k1) advertises progress and the [workspace](../../src/cli/tools.k1) acknowledges token creation. The [progress queue](../../src/language/progress.k1) keeps token types distinct, combines reports within a drain and waits for capacity before reading more data.
- **The original Lua plugin decides what to display.** It groups tasks, handles token reuse, requests animation ticks and schedules completed items for removal. The [guest adapter](../../native/plugins/src/progress.rs) exposes limited editor metadata during activation and stages one bottom overlay. It preserves a grapheme-aligned suffix if composed lines exceed the wire limit.
- **K1 owns the drawing.** The [renderer](../../src/plugins/progress-overlay.k1) accepts only a complete, validated response from the live owner. It copies the lines, truncates at grapheme boundaries within 60 display cells and paints above the status line. Replacement, unload and plugin worker loss retire the drawing and timers.

The [progress grant](../../src/cli/README.md#progress-permission) is explicit. Server messages may contain sensitive paths or other data. Select one trusted startup Lua script. Discovery, dynamic loading, other listeners and agent invocations do not inherit permission. A separate script can hold the viewport grant.

## Comparison and review

The previous checkpoint was `46a996d`. The [frozen journeys](../../phase95g6/baseline.json) at `5c77199` use Rust Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`. Both original profiles agreed in two runs each. The Rust fixture runs a byte-identical local copy under an alias so unrelated plugins stay off. The comparison caught nine altered observations and a plugin mutation that lost titles.

Two independent readers tested `33cde31` and tried to refute each other's findings. The coordinator reproduced all four. A single repair round fixed empty string tokens, numeric percentage strings, mixed-token burst order and a stale overlay after an oversized title. The [review cases](../../phase95g6/review.md) record inputs and source locations.

## Results

All 341 scored inputs matched candidate `aa149c599d5209cdb22f4de995ce174a42e76357`. The [reproduction guide](../../migration/README.md#phase-95g6-checks) and [run log](../../migration/phase95/runs/12.md) describe the environment.

| Check | Result |
| --- | --- |
| [Frozen terminal comparison](verified.json) | 12 public and 16 reserved cases on each of four builds. All 112 matched with zero failures and skips. Checked handshakes, text, coordinates, order, colors, emphasis, completion, position, dirty state and unchanged disk bytes. |
| [Extra comparisons](regressions.json) | 19 per build against both originals, including titles at the byte limit, token reuse, narrow views, Unicode and decimal inputs. |
| [Ordering](ordering.json) | Both Rust profiles and all K1 builds agreed on the row order for notifications delivered together and separately. |
| [Timers](timers.json) | All six builds animated, canceled old timers on token reuse and cleared the last completed item. K1 clearance took 2.958–2.994 seconds from visible completion. |
| [Live probes](live.json) | 26 per build covering permissions, startup, worker loss, forged and malformed replies, simultaneous guides, dialog interaction, reload, editing, bursts and the demo. |
| [Guest protocol](channel.json) | 14 checks per VM profile, including simultaneous client identities, activation, timer ordering, stale completion and a full overlay of long rows. |
| [Editor health](health.json) | 19 CLI, 11 configuration and file checks and eight PTY checks per build. The clean offline build passed. |
| [Earlier checks](earlier.json) | Rust baseline, history, keyboard, rendering, terminal, file, language and previous plugin suites through G.5. |
| [Motion](motion.json) | Ordinary cursor p95 0.351 ms with all 320 callbacks in order. Active progress p95 0.250 ms with 10 spinner frames observed. Both runs measured 320 movements at 60 Hz and excluded 20 warmups. |

Debug, release and K1 sanitizer builds each passed 52 static and 234 runtime tests. Clang ASan instrumented 924 K1 functions and the native port. Each worker profile passed 43 tests and each text bridge profile passed four. The release editor restored the terminal and macOS leaks reported zero leaked bytes after six bursts, reloads and unload. The installed pair matched the verified binaries and passed the live suite.

## Limits and rollback

- **Server and display.** One stdio server, one granted owner and one bottom overlay. K1 derives the client name from the first document language and omits the workspace root. General overlay APIs, multiple real servers and user-requested cancellation of background work remain open.
- **Input limits.** K1 accepts string tokens up to 4,096 bytes or integers from zero through 2⁵³ − 1. A progress value may occupy up to 16 KiB. Each title and message is limited to 4,096 bytes. Percentage strings are limited to 32 bytes and the supported range is 0–100. The guest sends at most 64 lines, 4,096 UTF-8 bytes per line and 32 KiB total.
- **Disconnect.** When the language server stops without an end notification, the original Lua plugin can keep spinning on both hosts. Use `:plugin-unload fidget` to clear it. Loss of the plugin worker itself clears the overlay automatically.
- **Compatibility.** The [inventory](inventory.json) exercises six workflows and records seven blockers. The [ungranted diagnostic](diagnostics.json) cannot supply activation metadata. The actual progress check uses the startup grant. Both Red profiles passed the 39 shipped plugin tests. Of 258 host entries, 133 have partial evidence and 125 are open. The [full gate](../../ROADMAP.md#phase-95-acceptance) and separately authorized live provider checks remain outstanding.
- **Rollback.** Omit the plugin and its grant at startup or restore both saved G.5 executables. Rebuild both from `phase-9.5-g-5` if needed. No changes to documents or saved sessions are required.
