# Phase 0 comparison contract

**Scope** — Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd`, default features and Vim editing. The contract covers detached paste on Apple Silicon macOS. K1 compilation, translation, timing and release approval belong to later phases.

## Execution

- Require two Rust debug passes and two Rust release passes. Run every case in its own process with a new home, working directory, configuration, socket and temporary files. The starting file is `end\n` at the beginning of Normal mode in an 80 × 24 viewport.
- Disable updates, AI, plugins and live language servers. The core adapter uses Red's in-memory recording LSP and captures publication order. Socket cases only consume clipboard protocol effects. No host clipboard requests or remote calls are part of this corpus.
- Use acknowledgments and correlated sequence numbers. Retry attachment only on a missing endpoint or busy owner, with a deadline. A timeout, crash, skipped case or extra event fails the run. Preserve failed IDs and reasons. Treat a known Rust failure as a finding requiring review before freezing.
- The nominal owner lease and deadlines remain Rust's. This suite exercises event order, independent of wall time. No scheduling race, random UUID or timestamp is used as a successful outcome. Use node indexes and parent references to preserve history relationships.
- Keep private fixtures outside the repository. Freeze input and output commitments before translation. Only the coordinator can score the reserved cohort. A shared OS account does not provide access isolation. Require a restricted workspace for an actual blind trial.

## Driver and result format

A visible case has a stable ID and either a sequence of core actions or a named wire scenario in [cases.py](../verification/cases.py). The [manifest](visible.json) hashes the UTF-8 canonical JSON input. For wire cases this identifies the scenario name. The protected hash of [wire.py](../verification/wire.py) pins the program that generates each frame. Expanded cases include specific boundaries, interruptions, transport failures and recovery.

- **Core driver.** A `send` action runs the pinned Rust client splitter through a duplex connection. Other actions are serialized Red input events. The observer records the input, optional sender sequence, response, transient clipboard effect and state after each action. The unmodified editor dispatcher still owns the edit.
  - The Rust observer records a completed paste and the actual insert-mode normalization result. It records requests at the LSP dispatch site and successful publication at the plugin boundary with the document revision. These are local boundary observations. They make no claim about a real plugin or server consuming an event.
  - Capture document bytes, revision, dirty state, mode, zero-based grapheme cursor, open transaction and history topology. Measure pending length for correctness. Log backing capacity separately so K1 can improve allocation policy.
- **Wire driver.** Start the unmodified Red binary via `--core-session`. Authenticate over its private Unix socket. Compare handshake, response ordering, disconnect, reconnect, displayed text, clipboard frames, shutdown status and final saved bytes. A malformed frame or aggregate overflow closes the client connection. The direct core exposes a typed failure through its error message instead.
- **Exact comparisons.** Each JSONL row carries `id`, `status`, `input_sha256`, isolated paths, ordered `steps` and `disk`. Core cases also include `initial`. Preserve ordered arrays and JSON value types. Case order within the file may vary. All required IDs must appear exactly once.
  - Strings over 256 UTF-8 bytes use byte count and SHA-256. Render deltas keep cursor, revision and row indexes plus a digest of the entire frame, including text, spans and styles. JSON serialization uses sorted keys, no insignificant whitespace and UTF-8 literals.
  - Validate the temporary fixture path against its declared root. The only in-frame substitution is the generated root in the save confirmation on row 23. Require the exact path, byte count, line count, padding and matching styled span first. Never normalize document content, arbitrary paths or errors.
  - The comparator must reject a changed revision, wrong error, reversed notifications, a leaked fragment in the saved file, missing ID, duplicate ID, skipped ID and wrong filename. Moving the temporary root and fixture together must pass.

## Witnesses

| Family | Trigger | Required observation |
| --- | --- | --- |
| P01 | Empty, ASCII, LF, CR, CRLF, trailing newline | Exact assembled, normalized and inserted bytes |
| P02 | 128 KiB − 1, 128 KiB, 128 KiB + 1 | A single paste up to the threshold, then ordered chunks |
| P03 | Two-, three-, four-byte scalars, decomposed accent, joined emoji and CRLF | Maximal scalar-aligned prefixes, lossless raw text and one normalization after assembly |
| P04 | Two partial chunks and a final chunk | No early patch, edit, publication or revision change. One completed render |
| P05 | Appearance, key, mouse or ordinary paste during assembly | Only appearance retains the old prefix |
| P06 | 16 MiB pending followed by one byte or a cancelling key | Exact limit accepted as pending. Overflow clears it. Next paste starts clean. Compare direct failure and wire closure separately. |
| P07 | Drop an active client and reconnect | Keep completed edits, discard the partial prefix, verify the saved file |
| P08 | Multiline paste, Escape, undo, redo | One history node, cursor, dirty flag, exact bytes and notifications in order |
| P09 | Control characters, malformed, unfinished or oversized frame, clipboard write | Preserve escaped bytes, handle invalid delivery and avoid repeating clipboard effects |

The [migration plan](../MIGRATION.md#proposed-thresholds) supplies the proposed eight-hour cap, repair limits and later latency and memory targets. Phase 0 checks the reference and comparison mechanism only. A green baseline does not authorize translation or a replacement editor.
