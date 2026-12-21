# Detached paste

From this directory, run `env -u NO_COLOR k1 test . --debug` and
`env -u NO_COLOR k1 build . --debug`. Repeat with `--optimize` in place of
`--debug`. Both builds write `.k1-out/candidate`. It speaks the
[Phase 1 binary protocol](../phase1/contract.md) on stdin and stdout.

- **Split.** `split-next` borrows a validated UTF-8 span. Start at byte zero
  and advance by each nonfinal part's byte length. The owner must keep the
  input unchanged until it consumes the last view.
- **Receive.** Start with zeroed `pending-paste`. Each chunk is copied into
  its heap list. The reported capacity includes the spare bytes. A final
  chunk moves the list into `completed-paste`. A plain paste cancels pending
  data and borrows the request bytes. Consume `as-bytes()` before the request
  ends, then call `release()` once. Keep a single owner for each list.
- **Interrupt.** Appearance keeps the prefix. Call `cancel()` for other
  interruptions, disconnects and shutdown. Cancellation and overflow free
  the backing list. The driver also releases it at EOF or on a failed request.
- **Normalize.** `normalize-in` copies the whole paste into the caller's
  arena, folding CRLF and CR to LF. The result survives input reuse until
  the destination arena resets or releases. The host owns insert decisions.
- **Measure.** A load owns a copy in a separate arena until replacement
  or shutdown. Each run uses an independent receiver, copies the sender's
  chunks and allocates a separate output. After writing the elapsed
  nanoseconds and output bytes, the driver restores the arena mark.

The driver rejects invalid UTF-8, unknown opcodes, truncated frames, requests
larger than 16 MiB plus one byte, payloads on A, R or B, and B before L.
EOF between requests succeeds. The aggregate limit applies to chunked
pastes. An overflowing C or F returns E and leaves the receiver idle.
