# Phase 9.5F · Controlled local agent turns

**The local agent trial passed.** Red K1 can stream a conversation, request a page of the active document, preview a proposed edit, obtain separate read and save decisions, and stop or revoke the provider. [Try the disposable demo](../../README.md#try-a-local-agent). The example is a deterministic local program. No model, account or external provider was used. [Full Phase 9.5 acceptance](../../ROADMAP.md#phase-95-acceptance) remains open.

## How a turn works

1. The user chooses a trusted local executable. The [K1 session](../../src/agent/session.k1) starts it only on demand. The first frame contains a prompt and two identifiers. The provider receives no automatic document, workspace path or transcript. One live user or explicitly granted plugin generation owns the session.
2. The [tool parser](../../src/agent/files.k1) checks one-based file pages and zero-based UTF-16 edit ranges. The [approval path](../../src/agent/approval.k1) checks the startup grants, provider, active file, previous read, live revision and saved bytes. The user can share a page of unsaved text. Dirty buffers cannot be overwritten by the agent in this batch.
3. An approved read can lead to a separate [save preview](../../src/agent/preview.k1). Arrow keys page through longer changes. Cancel is selected by default. Refusal suppresses further requests for that turn. A changed revision, reload or switch away invalidates a read.
4. [Changed lines](../../src/editor/line-hunks.k1) are applied in one editor transaction. [History](../../src/plugins/history.k1) identifies the session and turn. The standard checked save handles disk updates. Normal undo restores the buffer. Save after undo to restore the old file on disk.
5. [The Lua adapter](../../native/plugins/src/services.lua) exposes six control calls to ordinary commands. Only the initiating generation receives turn notifications. The manual read-only plugin tool path remains separate. Neither a listener nor a read-only invocation can authorize a request.

## Evidence

The previous checkpoint was `4861781`. The [baseline](../../phase95f/baseline.json) at `f8fcded` uses Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, host API 0.23.0. A [small observer](../../phase95f/oracle.rs) in a disposable source archive invoked the original parser and editor dispatcher through Red's test interface. Debug and optimized profiles agreed twice. The comparator caught 13 altered observations. Replacing the end of a valid emoji edit with a position inside its surrogate pair also failed as expected.

Two readers independently challenged `41e9b5c`. One repair round corrected ownership, file policy, large line numbers, cursor and viewport preservation, and unchanged-save behavior. A reviewer follow-up ended early. The coordinator reran multi-step sequences directly against both Rust and K1 profiles. The [findings](../../migration/phase95/FINDINGS.md#batch-f) include that limitation and test-fixture corrections. All 223 evaluated inputs matched `0e76566e7dea216e43a5afe2aff9a2a6395043b1`.

| Check | Result |
| --- | --- |
| [Editor tools](verified.json) | 38 public and 24 held-out cases per build. Compared page data, normalized failure causes, write flags, revision changes, buffer contents, dirty state and disk bytes. |
| [Additional comparisons](regressions.json) | 36 per build, including UTF-16, line endings, malformed or coincident edits, unchanged saves, rereads and a rejected stale write after a successful save. |
| [Terminal checks](live.json) | 40 per build. Covered visible decisions, preview paging, plugin grants, streaming, late frames, provider loss, cancellation, changed paths, cursor position, undo, reset and fresh sessions. |
| [Plugin channel](../../phase95f/channel_f.py) | Both workers matched ten injected event payloads replayed through Red's CLI. Checked six command shapes, stale and denied replies and the example plugin. |
| [POSIX checks](../../phase95f/port_test.c) | ASan and UBSan covered file policy, environment isolation, transfer and process cleanup. |
| Builds | 39 static and 160 runtime tests per debug, optimized and K1 sanitizer build. The separate Clang ASan build instrumented 770 K1 functions and the native port. Both VM profiles passed 33 tests each. Both Unicode profiles passed two each. |
| [Standalone editor](health.json) | 19 CLI, 11 guard and eight PTY checks per build. The offline standalone build also passed its smoke checks. |
| [Earlier checks](earlier.json) | The protected Rust, history, keyboard, rendering, terminal, file, language, plugin, workspace, package, dialog and service suites passed. |
| [Cursor response](motion.json) | Both engines and the visits package active. Median 0.176 ms, p95 0.333 ms. |
| [Pending conversation](agent.json) | The local provider waited throughout the same workload. Median 0.180 ms, p95 0.326 ms. The editor stopped the turn afterward. |

Both runs sent 320 keys at 60 Hz, excluded 20 warmups, checked every cursor notification in order and met the 16 ms p95 limit. The editor-only macOS leak probe reported zero leaked bytes and restored the terminal after six cycles of declining reads, approving edits, undoing, cancelling and resetting. The original two-file launch opened editor.k1, switched to app.k1 and exited cleanly. The installed pair matched the scored hashes. Final required comparisons had no failures or skips. See the [reproduction guide](../../migration/README.md#phase-95f-checks) and [run 6](../../migration/phase95/runs/6.md).

## Limits and rollback

- The Rust dispatcher establishes editor-tool behavior. Notification replay and scripted terminal tests cover other boundaries separately. No production provider protocol, credentials, model selection, persisted session recovery, full agent pane, or user workspace was tested.
- Use only trusted executables. A minimal environment and process group do not prevent independent OS access. File grants cover one existing regular file directly under the root. The [CLI guide](../../src/cli/README.md#local-agent-permissions) lists limits. There is one active turn, no prompt queue and no automatic reconnect or replay of an interrupted request.
- Long replies are clipped in the status line. The session retains up to 64 KiB. A bounded line comparison can coalesce distant changes when its budget is exhausted. If a checked save fails after the transaction, the change can remain dirty and undoable. The editor refuses to overwrite a conflicting disk image.
- [The compatibility register](../../migration/phase95/coverage.tsv) retains partial bindings and open APIs. The next unit must check unchanged bundled plugins and reconcile outstanding work. A real provider smoke test still requires separate authorization.

Restore both binaries from `phase-9.5-e` and remove the new flags and scripts to roll back. No persistent session format changed. Files the user expressly saved remain ordinary files.
