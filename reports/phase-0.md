# Phase 0 · Rust verification report

**Ready for review.** The reference produced the same results across debug and release, and the comparator caught all eight injected faults. The next decision is whether to authorize the bounded K1 paste pilot. No production K1 code was written.

## What passed

Red `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` on an Apple M5 Max running macOS 27.3. [Run details](phase-0.json) record the Rust and Cargo versions, SDK, K1 distribution and module digests, binary hashes, protected files and per-pass measurements.

| Rust build | Pass | Visible | Reserved | Failed | Skipped |
| --- | --- | ---: | ---: | ---: | ---: |
| Debug | 1 | 30 | 6 | 0 | 0 |
| Debug | 2 | 30 | 6 | 0 | 0 |
| Release | 1 | 30 | 6 | 0 | 0 |
| Release | 2 | 30 | 6 | 0 | 0 |

These are 36 distinct cases and 144 executions in the baseline matrix. The 30 visible cases cover all nine families, with 24 through the Rust probe and six through the unmodified CLI's Unix socket. The six reserved cases exercise additional Unicode and chunk boundaries. A second run against the frozen results reproduced the matrix. No inherited failure surfaced in this scope.

All four visible runs had the same canonical trace SHA-256, `0f04c5bc077fb29265f134d36012e49ff653b4887583974ab0bbf78193920ece`. The [committed JSONL](../specification/rust.jsonl) also includes stable fixture paths, so its file digest differs from the canonical trace digest.

**Terminal check.** All [four additional PTY checks](terminal.json) passed using the original CLI. Red inserted 128 characters into a 2,000-line Unicode file with CRLF endings. In both profiles, each full or incremental LSP run produced one change notification. The local server reconstructed the expected document and the saved bytes matched.

## What a K1 implementation must preserve

- **P03-crlf** split a CRLF at byte 131,072. The first chunk left the document at revision 0. Assembly yielded 131,074 bytes and normalization yielded 131,073 bytes, then one change.
- **P06-overflow** accepted 16 MiB as pending. One additional byte produced `detach paste exceeds 16777216 bytes before completion` at the core. The wire client observed connection closure. Fresh input after recovery contained no stale prefix.
- **P06-cancel** and **P06-overflow** left an empty string with 16,777,216 bytes of backing capacity in every build. The proposed 90% reduction means at most 1,677,721 bytes still reserved. Measure process RSS separately. Benchmark the simple Rust cleanup variant before attributing savings to K1.
- **P07-reconnect** kept the completed prefix, discarded unfinished text and saved exactly `kept fresh end\n`.
- **P08-undo-redo** committed one edit. Undo restored `end\n`, cursor (0, 0) and clean state. Redo restored the text and dirty state. Every mutation issued an LSP change before the plugin publication marker.

## Confidence in the checks

- The [comparator](../verification/compare.py) rejected a wrong revision, wrong error, reversed notification order, leaked text, missing case, duplicate case, skipped case and wrong fixture name. It accepted relocation of the temporary directory.
- The first socket replays differed in the randomized path in the save confirmation. The driver now validates the exact line and styled span before substituting only that root. Text and error content elsewhere remain exact.
- The first release probe linked a stale library from a shared Cargo target and failed to compile. The [build](../verification/build.py) now isolates Cargo targets by source tree. The scored binaries came from the corrected build. The linked Rust reference stayed clean.
- The coordinator checked source and [protected file hashes](../specification/protected.sha256) around the runs. Only [commitments](../specification/held-out.json) enter Git for the private cohort. The local cache is outside this checkout but accessible to the same OS account. Enforce separate worker access before claiming a blind trial.

## Limits and handoff

- Scope ends at a Rust reference and an independently checked comparator on Apple Silicon macOS. The suite does not establish K1 parity, language-level memory savings, other platform support or release readiness.
- The probe observes actual dispatch and notification sites. The terminal fixture verifies actual local LSP delivery. Production plugins, external servers, timing-sensitive races, full-editor behavior and final application packaging remain outside this slice.
- The 16 MiB case proves acceptance as pending followed by cancellation or overflow. It does not benchmark inserting a 16 MiB document.
- About 11 minutes elapsed from the first Cargo build through the frozen replay on 2026-12-21. One coordinator, no translation or review workers, no hosted fleet and no candidate repairs. Human effort and model cost were unavailable. No independent candidate review took place.

Use the [reproduction commands](../README.md#reproduce-on-this-mac) to inspect the results. Review [the contract](../specification/contract.md) and [the proposed thresholds](../MIGRATION.md#proposed-thresholds) before moving to Phase 1.
