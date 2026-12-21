# Working on the Red K1 pilot

Read [MIGRATION.md](MIGRATION.md) and the [comparison contract](specification/contract.md) before changing a slice. The current milestone ends at review of the Rust baseline. Start production K1 work only when the user calls for the next phase.

## Keep the reference independent

- Use the Red revision in the contract. Leave `reference/` pristine. Build instrumentation in `.work/observed/` with `verification/build.py`.
- The coordinator owns Git, expensive builds, fixtures, scoring, and the frozen manifest. Keep one Cargo build running at a time.
- Give a translator only the selected Rust source, visible cases, contracts and `candidate/` write access. Keep private inputs and scoring output out of worker contexts.
- Run in temporary homes with local fixtures. Never replay writes against a user's files, clipboard, live plugins, LSP servers or accounts.
- Run `env -u NO_COLOR python3 -B verification/run.py` after a build. Investigate a mismatch before changing expectations. Record inherited failures and every skip.
- Verify the protected hashes before and after a handoff. A changed contract requires a versioned baseline and a review of affected passes.

## Write idiomatic K1

- Follow the [pinned K1 style guide](https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#style) and [Red porting decisions](MIGRATION.md#idiomatic-k1-for-red).
- Use kebab-case, uppercase snake-case constants, two spaces, companion namespaces, verb-led operations and explicit copy or view names.
- Design useful zero values. Prefer spans for reads, buffers for mutable views and lists for growth.
- Name the owner of every escaping view and the operation that invalidates it. Copy stored text into its destination allocator. Pair scoped acquisition with `defer`.
- Name coordinate units. Distinguish UTF-8 bytes, scalar indexes, graphemes, display cells and UTF-16 offsets.
- Handle recoverable failures with typed results or optionals. Preserve the existing wire vocabulary, errors and ordering.
- Keep editor decisions, document mutation, undo and rendering under their existing owners. Do not add a second mutation path.
- Test all candidate cases in debug and optimized modes. Keep static and runtime coverage separate. Review held-out cases only after freezing the candidate.
