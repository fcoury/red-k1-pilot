# Red from Rust to K1

**First decision — build the comparison harness, then try detached paste.** A successful trial earns a review of the text foundations. Keep the Rust editor available throughout. This is a fresh plan based on upstream Red, independent of any other port.

**Status · 2026-12-21** — [Phase 0 verification](reports/phase-0.md) covers the Rust reference. The three K1 examples below passed static and native tests in debug and optimized builds on Apple Silicon. No K1 port has been scored.

[Baseline](#baseline) · [K1 style](#idiomatic-k1-for-red) · [Verification](#freeze-the-checks-first) · [Paste pilot](#detached-paste-pilot) · [Review](#review-and-decide) · [Roadmap](#migration-roadmap)

## Baseline

| Item | Pin or contract |
| --- | --- |
| Rust reference | [codersauce/red at `705bf1bd`](https://github.com/codersauce/red/tree/705bf1bd203f49d99aeedd9468bad19a1ffa54bd) |
| Toolchain | Rust and Cargo `1.99.1`, locked dependencies, default features, default Vim editing model for the pilot |
| `Cargo.lock` SHA-256 | `f52fc31b3e8d99b00adf13c0543c849345d42b450736f519623e20f788b332e8` |
| K1 reference | [kolemannix/k1 release `v2026.12.02`](https://github.com/kolemannix/k1/tree/a5b74b2bd87b588428a9a2e2a62707b8b632ef8c) |
| K1 compiler SHA-256 | `d32fb3e380c9d54c8c2887f626c9332e32d7d08738e82cac6c031e9c283012fa` for `bin/k1` on this Mac. The executable reports `0.1.0`. |
| First host | `arm64-macos`. Record the macOS version, SDK, CPU, compiler, module hashes and runner versions with the first run. |

Red has [23 workspace members][workspace], including 17 Husk packages. The [CLI][main] starts interactive and detached sessions. The [session owner][owner] retains state when a client disappears. [Revide][revide] embeds that same editor in a native window. Preserve one editor core across all three paths.

```mermaid
flowchart TD
    T[Terminal] --> E[Editor]
    D[Detached client] --> S[Session owner]
    S --> E
    R[Revide] --> E
    A[Plugins and agents] --> E
    E --> X[Action dispatcher and transaction]
    X --> B[Buffer]
    B --> H[Undo history]
    B --> N[Revision and change notifications]
    N --> L[LSP and plugin observers]
    E --> V[Renderer]
```

The [edit pipeline][edits] defines the invariants. The editor starts or joins a transaction. Only the buffer mutates document text. Undo restores the cursor and dirty state. The dispatcher flushes any outstanding change notification. Rendering projects that state. Preserve these responsibilities even as files and types change.

## Idiomatic K1 for Red

Use the K1 project's [Style section][style] as the starting point. It matches [upstream at `766d1d18`][latest-style] on the assessment date. The [reference][reference] is maintained with AI assistance. Resolve doubts against the pinned compiler, [feature tests][features] and shipped core and standard modules. Keep a short test for any surprising behavior.

### Upstream conventions

| Topic | Convention | Example for this port |
| --- | --- | --- |
| Identifiers | Use lowercase kebab-case for namespaces, types, variants, fields, functions and locals. Use uppercase snake case for constants. | `pending-paste`, `final-chunk`, `MAX_PENDING_PASTE_BYTES` |
| Vocabulary | Name data with nouns and operations with verbs. Use short accessors. End function-pointer names in `-fn`. | `cursor`, `append-chunk`, `len`, `cap`, `emit-fn` |
| Records | Omit a repeated field or parameter name when the type already names it. Keep one-use record shapes anonymous. | `type selection = { start: position, end: position }`, `fn advance(*cursor, n: int)` |
| Zero and construction | Design a useful zero value. Supply required fields in `new` and default the others with `.0`. Use `init`, `init-in` or `init-from-buffer` for fixed storage. | Zero pending state means idle. A fresh cursor starts at the origin. |
| Copies and views | `as-x` borrows, `to-x` produces an owned conversion, `from-x` copies and `wrap-x` exposes unchecked backing storage. Use `x-from` for a conversion. | `as-entries` returns a view. Document who keeps the entries alive. |
| Mutation | Use the verb for changes in place and the past participle for a copy. | `sort` and `sorted` |
| Collections | Prefer `span[t]` for read access, `buffer[t]` for mutable views and `list[t]` when the caller needs to append. | Return a span of render rows and keep the growable list in its owner. |
| Numbers | Prefer `int` for ordinary integers, `size` for byte counts and indexes, and fixed widths where a protocol requires them. | `byte-offset: size`, `revision: u64` |
| Formatting | Follow the guide's two-space examples. Split long calls and literals over lines, aligning named assignments. Use `#static` for local constant tables. | One field or argument per line in a long message. |

- **Use [namespaces and companion methods][names].** Group behavior in `ns for cursor`. Use `self` for value receivers and `*self` to mutate the caller's state. A normal method call supplies the receiver address automatically. Use `.&` deliberately for dynamic views where copying would change ownership.
  - A directory with `build.k1` defines a [module][modules]. Its folder already gives it a root namespace. Keep filenames in kebab-case as a Red convention.
  - Use `_` for internal helpers. K1 has no source-level privacy barrier here, so enforce Red's mutation boundary with dependency checks.
- **Express control flow directly.** Match tagged `either` values with `if value is { … }`. Use `require … else` for early exits, `.try` to propagate compatible failures and the final expression for a return value.
  - Use `?t` for absence and `result[t, e]` when callers need the reason. Reserve `.!`, assertions and crashes for proven invariants or test expectations.
  - Prefer `text.non-empty()`, `items.[i]`, `and`, `or` and `not`. Write spaces around arithmetic operators so `a - b` and `a / b` cannot be mistaken for names or paths.
- **Use abilities where callers need interchangeable behavior.** Prefer concrete types for the first implementation. Introduce an ability for a real interface such as a writer. Keep lambda captures explicit and check their lifetimes.

### Red-specific porting decisions

These choices apply to this project. Record exceptions, evidence and regression cases in the decision log before relying on them.

| Rust source pattern | K1 decision | Review question |
| --- | --- | --- |
| `String`, `&str` or `Cow<str>` | Treat `string` as a byte view. Use `copied-in` when a value must outlive the input owner. | Can the caller still read it after a frame reset or list growth? |
| `Vec<T>` and slices | Keep one growable owner. Expose a view with a stated lifetime. Assignment can share backing storage. | Does any view survive a reallocation? |
| `Clone` on nested data | Copy pointed-to fields explicitly into the destination allocator. Use a complete literal for deep copies. | Will adding a new borrowed field force a review? |
| `Option`, `Result` and `?` | Use [optionals and typed results][results]. Translate error text at the UI or wire boundary. | Can a caller distinguish absence, invalid input and a failed operation? |
| `Drop` and guards | Register `defer` immediately after acquiring a scoped resource. Give persistent resources one explicit owner and cleanup path. | What happens on early return, cancellation, disconnect and shutdown? |
| `Arc`, `Rc`, locks and Tokio tasks | Start with one editor owner. Pass owned events or stable handles between workers. Specify reply order, cancellation and joins. | Can a late reply mutate the wrong session? |
| Serde and native libraries | Keep versioned codecs at the boundary. For a temporary C interface, document sizes, encoding, allocation, release and errors. | Can both sides read old fixtures and release values exactly once? |

**Allocate by lifetime.** Follow the [memory guide][memory] and [shipped deep-copy example][deep-copy]. Use a scratch arena per frame or request, a separate owner for an unfinished paste, and document or history storage for persistent edits. Set the ambient arena deliberately. K1 does not reset temporary memory automatically.

- Keep a list and its backing bytes in compatible storage. A shallow collection copy still aliases its elements' data.
- A span returned by `as-x` is valid only until its owner mutates, resets or releases the referenced storage. Document a narrower or longer guarantee when proven.
- `reset` allows reuse. `release` returns the owned regions. A logical clear alone is insufficient evidence of memory reclamation. See [arena implementation][arena].
- Validate lengths before allocating. Use `incoming > limit - pending` only after establishing `pending <= limit`. Preserve Rust's overflow behavior at every boundary.

**Name all five [text coordinates][unicode].** Use bytes for storage and transport, Unicode scalars for edits, graphemes for cursor movement, terminal cells for layout and UTF-16 code units for LSP. Name conversions by both units. Require valid UTF-8 at text boundaries and keep raw input as bytes until validated. The [K1 string APIs][strings] index bytes, and `split` drops a trailing empty piece. Preserve final newlines explicitly.

### Three tested examples

Each block is a standalone `.k1` file. Run `k1 test example.k1 --debug` and `k1 test example.k1 --optimize` from a scratch directory. Both modes run [static and native tests][tests] for these examples. Keep tests close to the behavior with `fn(test)`. Reserve `fn(test-runtime)` for host-dependent operations such as sockets.

**1. Preserve the reason for a failure.** This illustrative line selector converts a one-based number to an index. Red's own operations must follow their individual contracts, including clamping where required.

```k1
type line-error = either { before-start(int), past-end(int) }

fn resolve-line(number: int, count: int): result[int, line-error] {
  if number < 1 { return :err :before-start number }
  if number > count { return :err :past-end number }
  :ok (number - 1)
}

fn(test) resolves-line-numbers() {
  assert(resolve-line(1, 3) is :ok 0)
  assert(resolve-line(3, 3) is :ok 2)
  assert(resolve-line(0, 3) is :err :before-start 0)
  assert(resolve-line(4, 3) is :err :past-end 4)
}
```

**2. Keep persistent bytes with their owner.** The history owns a list whose elements survive the scratch reset. Both the list storage and the text use the session arena. The returned span is a view.

```k1
type history = { entries: list[string] }

ns for history {
  fn add-in[a: allocator](*self, alloc: a, text: string) {
    if text.non-empty() { self.entries.append-in(alloc, text.copied-in(alloc)) }
  }

  fn as-entries(self): span[string] { self.entries.as-span() }
}

fn(test) keeps-entries-across-frames() {
  let session = arena/init(64 * arena/kb)
  defer session.release()
  let frame = arena/init(64 * arena/kb)
  defer frame.release()
  let log: history = .0

  let label = "window 1".copied-in(frame)
  log.add-in(session, label)
  frame.reset()
  assert-equals(log.as-entries(), ["window 1"])
}
```

**3. Check text boundaries.** The last letter uses `e` followed by U+0301. The string has eight bytes, four scalars and three graphemes. This test covers the first two counts and UTF-8 validity. Grapheme segmentation needs separate fixtures.

```k1
use std/utf8

fn(test) distinguishes-text-units() {
  let text = "a👋é"
  assert-equals(text.len(), 8)
  assert-equals(utf8/count-code-points(text), 4)
  let bytes = text.span-bytes()
  assert(not utf8/is-valid(bytes.take(2)))
  assert(utf8/is-valid(bytes.take(5)))
}
```

### Style review before accepting a slice

- [ ] Names, receivers, constructors and return types follow the guide. Preserve public keys and wire spellings exactly.
- [ ] Each borrowed view names its owner and invalidation point. Every deferred operation owns its inputs or has a proven lifetime.
- [ ] Each index has a unit. Storage limits apply before allocation. Invalid input follows the Rust error path.
- [ ] New abstractions have a concrete caller. Tests exercise cleanup after early exits and the next operation after failure.
- [ ] Each ambiguous mapping records its Rust location, K1 decision, alternatives considered, test ID and unresolved risks.

## Freeze the checks first

The pilot uses the following layout. See the [reproduction instructions](README.md) and [comparison contract](specification/contract.md).

```text
red-k1-pilot/
├── MIGRATION.md
├── reference/             pinned Rust checkout
├── candidate/             fresh K1 module with build.k1
├── specification/         contracts, decisions and manifest
├── verification/          drivers, comparator and visible fixtures
├── benchmarks/            workloads and raw samples
└── reports/               immutable snapshots and decisions
```

Keep held-out cases in separate coordinator-only storage outside worker access. Record hashes and IDs in the scoring manifest. If this separation is unavailable, disclose it and withhold claims about blind evaluation.

1. **Pin the reference.** Create a fresh isolated Red worktree with `wt` at the exact revision above. Keep the source unchanged. Use a disposable copy for instrumentation. Pin tool versions, dependencies, input bytes, generated seeds, comparator, build profiles and protected-file hashes.
2. **Record each scenario.** Store its stable ID, initial state, ordered input events, expected observations after each event, errors, side effects and final state. Separate externally observable behavior from diagnostic counters.
3. **Control side effects.** Use distinct temporary homes, config roots, files, sockets and in-memory clipboards for each run. Disable remote services and updates. Use local LSP and plugin fixtures. Record time, generated IDs and scheduling inputs for replay. Prevent duplicate writes to real workspaces.
4. **Run Rust twice per required build.** Investigate differences before translating. Normalize only preregistered differences such as temporary roots, generated IDs and timestamps. Preserve ID equality, ordering, event counts, result bytes and error meaning. Record inherited failures and reasons for every skip.
5. **Challenge the comparator.** On disposable results change one value, substitute an error and delete a case. All three must fail. A permitted path substitution must pass. Reject duplicate case IDs. Stop if the comparator is unreliable.
6. **Freeze the contract.** Lock the cases, performance limits and result schema before a translator sees the visible suite. Recheck protected hashes after each handoff. Use new held-out cases after scoring a candidate.

### Verification assets in Red

| Existing evidence | How to reuse it |
| --- | --- |
| [CLI configuration][cli-tests] and [language detection][filetype-tests] | Drive each executable with the same arguments, stdin and isolated files. Compare exit code, stdout, stderr and parsed output where specified. |
| [Editing replay][replay] | Reuse terminal input and saved-byte checks. Its local LSP fixture independently reconstructs the document. It also depends on Rust performance logs, so replace those waits with observable completion signals for K1. |
| [Detached benchmark][detach-bench] | Adapt the PTY driver in a disposable copy. Parameterize the binary, remove its forced color override, replace sleeps with acknowledgments and assert resulting document state. |
| [Rust editing harness][editing-tests] and [detached tests][paste-tests] | Extract initial state, events and assertions. These tests construct Rust objects, so they cannot directly grade a standalone K1 executable. |
| [Architecture checks][architecture] | Recreate dependency and mutation checks for K1. Retain the invariant that only the buffer performs raw edits. |

Useful Rust baseline commands for the isolated reference follow. They exercise Rust only. The comparison driver still needs to be built.

```fish
env -u NO_COLOR cargo test --locked -p red --lib paste_chunks
env -u NO_COLOR cargo test --locked -p red --lib oversized_pending_paste_is_rejected_and_cleared
env -u NO_COLOR cargo test --locked -p red --lib production_editor_owner_survives_client_drop_and_reattach
env -u NO_COLOR cargo test --locked -p red --test editing bracketed_paste_inserts_multiline_text_once
env -u NO_COLOR cargo build --locked --release -p red --bin red
env -u NO_COLOR python3 scripts/edit_replay_bench.py --binary target/release/red --scenario paste --unicode --crlf --lsp incremental
```

## Detached paste pilot

**Question.** Can a small K1 component preserve Red's detached paste behavior while releasing cancelled paste storage promptly?

| Unit | Responsibility | Evidence |
| --- | --- | --- |
| Client splitter | Send one `Paste` at or below 128 KiB. Above it, back up each split to a UTF-8 scalar boundary and flag the last chunk. | [Rust sender][sender] |
| Session accumulator | Preserve raw bytes across chunks. Emit one complete paste, clear on cancellation or reject over 16 MiB. | [Owner logic][accumulator] and [IPC limits][ipc] |
| Insert-mode normalization | After assembly, fold CRLF and solitary CR to LF. An empty normalized paste produces no insert action. | [Normalizer][normalize] and [insert path][insert] |

**Keep this order.** A CR at the end of one chunk can pair with an LF at the start of the next. Normalizing the two fragments independently would insert an extra newline.

Use a standalone K1 process and a Rust reference driver with the same sequence of events. First compare the boundaries, raw payloads, state transitions, errors and normalized output directly. Then substitute each candidate operation in a disposable Rust integration host, bypassing the replaced Rust operation exactly once. Route the result through normal editor handling. Keep the reference binary untouched.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Pending paste
    participant E as Editor
    participant B as Buffer and history
    C->>P: Nonfinal UTF-8 chunk
    P-->>C: Same revision, no changed rows
    alt Completed
        C->>P: Final chunk
        P->>E: One assembled paste
        E->>B: Normalize and apply through a transaction
        E-->>C: Correlated render delta
    else Interrupted or oversized
        P->>P: Discard unfinished bytes
        P-->>C: Preserve the reference outcome
    end
```

The candidate owns pending bytes until cancellation or successful handoff. If the consumer retains the completed text, move its backing owner or copy it into the consumer's allocator before releasing the paste arena. Never queue a view into released memory.

### Required cases

| ID family | Stimulus | Compare after each step |
| --- | --- | --- |
| P01 | Empty, ASCII, LF, CR, CRLF and a final newline | Exact bytes, normalized text and empty-input behavior |
| P02 | 128 KiB minus one byte, exactly 128 KiB and one byte over | Event kind, chunk lengths, ordering and final flag |
| P03 | Split near 2-, 3- and 4-byte scalars, combining marks, CJK, emoji and a CRLF pair | Valid UTF-8, identical raw concatenation and normalization only after assembly |
| P04 | Several incomplete chunks, then completion | No early edit, unchanged intermediate render revision, empty intermediate patches and one completed paste |
| P05 | Appearance event, ordinary key, mouse, or complete paste between fragments | Appearance preserves pending bytes. Other input events discard them before normal handling. |
| P06 | Aggregate of exactly 16 MiB and one byte over, followed by fresh input | Accept the limit, reject overflow, verify exact core error and clean recovery |
| P07 | Disconnect mid-paste and attach a second client | Previously committed text survives. No fragment crosses clients. |
| P08 | Insert multiline text, exit insert mode, undo and redo | Document bytes, grapheme cursor, dirty state, history grouping, revision and ordered notifications |
| P09 | Escaped control bytes, malformed or truncated frames and interrupted delivery | Distinguish frame rejection, connection closure and core failures. Preserve clipboard effects and response order. |

The [wire protocol][ipc] has a 2 MiB frame bound, separate from the aggregate limit. Exercise large pastes through legal frames. Compare core errors separately from what a socket client observes. [The server][server-input] can end a connection when input handling fails. Reconnect before testing recovery on that path.

Use the existing [one-undo test][undo-test] and [cross-client test][reconnect] as witnesses. Give each concrete case its own ID. Measure the actual number of passes, failures and skips by build. Each row describes a coverage family. The [visible manifest](specification/visible.json) identifies the individual cases.

**Excluded from this trial** — reimplementation of the transport, editor, renderer, text store, clipboard service, LSP, plugin runtime and Revide. Use the Rust host and local fixtures to observe downstream effects. No live services, release changes or hosted fleet.

### Proposed thresholds

Agree on these limits before starting. They are design targets with no baseline measurements yet.

| Measure | Pass condition |
| --- | --- |
| Coverage | Every required case runs in Rust debug and release and K1 debug and optimized modes on Apple Silicon macOS. Run K1's static and native tests where applicable. |
| Correctness | Zero unexplained differences, missing cases, unexpected side effects or unresolved material risks. |
| Latency | Optimized K1 p95 processing time at most 1.10 times Rust for each fixed workload. Record end-to-end latency separately. |
| Cancelled storage | At least 90% less retained paste storage than unmodified Rust after cancelling a 16 MiB pending paste. Track peak memory separately. |
| Safety | Review lifetimes, overflow and cleanup. Run supported native sanitizer checks. Investigate every failure and document any missing coverage. |
| Budget | Eight hours elapsed, at most four roles including the coordinator, at most three repair rounds. Stop after two rounds without progress. No paid fleet. |

Benchmark both implementations on the same idle host with preloaded data, 20 warmups and 100 measured operations per workload. Alternate their order. Use a small paste, a boundary-crossing Unicode paste and a 1.5 MiB multiline paste. Exclude build time, process startup and harness serialization from the component timer. Keep those costs visible in the end-to-end report.

Measure bytes still reserved for the pending paste immediately after cancellation, before accepting new input. Count backing capacity and retained arena regions, including spare capacity. Report RSS separately. Rust's `String::clear` keeps its capacity. Compare a disposable Rust variant that releases the allocation too, so the report separates cleanup policy from language effects. If the reference retains zero bytes or the counters cannot be compared fairly, revise the measure before scoring.

## Review and decide

1. **Assign ownership.** The coordinator owns Git, reference adapters, fixtures, scoring and expensive builds. One translator owns the K1 implementation and repairs. Give each reviewer a separate place to submit findings. Enforce any hard spend limit before starting.
2. **Freeze the draft.** Hash the candidate and protected inputs. Give two independent readers the frozen source, rules and draft without the author's reasoning. One reviews behavior. The other traces lifetimes, ordering, error paths and cleanup.
3. **Reproduce findings.** Require the smallest input, reproduction command, observations from both implementations and source locations. After independent submission, each reader tries to refute the other's cases. Track confirmed, refuted and unresolved findings separately.
4. **Repair once per round.** Keep confirmed cases as regressions. For a repeated mistake, revise the shared decision, examine every affected site and invalidate stale results. Stop at the agreed limits.
5. **Score the final snapshot.** Rebuild from clean inputs, rerun the required matrix and audit stubs, disabled tests and safety assumptions. Score hidden cases only after freezing. Report reviewer discoveries separately. Disclose any reduced review or isolation coverage.

| Decision | Rule |
| --- | --- |
| **Proceed to the next slice** | All required cases ran, no unexplained differences or unresolved material risks remain, and the operational target and budget were met. |
| **Revise and repeat** | The approach remains viable but measurement, coverage or the candidate needs a bounded correction. Freeze fresh hidden cases before rescoring. |
| **Stop** | Comparison remains unreliable, risks cannot be bounded, the budget is exhausted or the next target cannot be supported. Preserve all evidence. |

Report hashes, scope, reproduction commands, per-build totals, skip reasons, findings, fixes, outstanding risks, timing, worker usage, human effort and cost. Mark unavailable figures explicitly. One successful trial supports the next slice only.

**Rollback.** Discard the experimental adapter and run the unchanged Rust binary against untouched data. During later migrations, keep a working Rust path until the relevant compatibility and recovery checks pass. Test upgrades and rollback on copies before allowing writes to existing sessions.

## Migration roadmap

Each row is a separate funding decision. Split large rows into independently testable slices before implementation.

| Phase | Scope | Evidence to advance |
| --- | --- | --- |
| 0 | Reference builds, event drivers and comparator | Fault injection fails as expected and repeat runs agree |
| 1 | Detached paste | The full pilot contract passes |
| 2 | Unicode, tabs, coordinates and wrapping | Cursor positions, grapheme boundaries, UTF-16 offsets and cells match |
| 3 | Text storage, buffers, replacements and revisions | Seeded edit sequences and large-file workloads agree |
| 4 | Transactions, branching undo, marks and dirty state | Undo, redo, pruning and recovery reproduce the same state |
| 5 | Vim actions, counts, operators, macros, dot-repeat and Helix | Input sequences through the real key dispatcher agree in both editing models |
| 6 | Grid, views, splits, styles and scrolling | Frame contents and [motion performance][performance] meet the frozen limits |
| 7 | Standalone CLI, terminal lifecycle, config and files | Open, edit, save, fail safely, restore the terminal and reopen |
| 8 | Workspace search, syntax, formatting and LSP | Local fixtures match full and incremental changes, cancellation and stale replies |
| 9 | Plugins, Husk, Lua and agent tools | Existing [host contracts][plugins], permissions, ordering and failure isolation pass |
| 10 | Detached sessions, Revide and packaging | Resume, reconnect, native rendering, accessibility and target-specific smoke tests pass |
| 11 | Retire transitional Rust components | A clean build, dependency audit, release rehearsal and rollback succeed on all supported platforms |

### Release blockers to resolve before committing to a full replacement

- **Platform coverage.** Red [ships four desktop targets][release]. The installed `k1 --help` lists Apple Silicon macOS and x86-64 Linux as desktop targets. Windows x86-64 and Intel macOS need a proven build and test path. Recheck at every toolchain upgrade.
- **Unicode and dependencies.** Prove grapheme segmentation, display width and tab behavior independently. Track replacement, temporary native bridge, ownership and removal conditions for Ropey, Vimlet, Crossterm, Tree-sitter, Tokio and Lua.
- **Husk.** Keep its host boundary stable and scope its compiler and runtime separately. A K1 editor using Rust-hosted services still carries a Rust dependency.
- **Persistence.** Test [versioned recovery][recovery] for dirty buffers, undo trees, marks, divergent files, interrupted writes and future schemas. Require successful downgrade on copied fixtures before retiring the Rust reader.

**First deliverable when implementation begins** — a repeatable Rust trace for P01 through P09 and an independent comparator that rejects all three injected faults. Begin K1 translation only after that check succeeds.

[style]: https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#style
[latest-style]: https://github.com/kolemannix/k1/blob/766d1d18dfbc6a24ce803a94abb1905369e103c8/docs/ai_docs/k1.md#style
[reference]: https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md
[features]: https://github.com/kolemannix/k1/tree/v2026.12.02/test_src/suite1
[names]: https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#names-and-namespaces
[modules]: https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#modules
[results]: https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#optional-and-result
[memory]: https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#memory
[deep-copy]: https://github.com/kolemannix/k1/blob/v2026.12.02/modules/http/http.k1#L119-L131
[arena]: https://github.com/kolemannix/k1/blob/v2026.12.02/modules/core/arena.k1#L74-L105
[strings]: https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#strings
[tests]: https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#tests
[workspace]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/Cargo.toml#L19-L46
[main]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/main.rs#L291-L342
[owner]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/headless/mod.rs#L20-L86
[revide]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/crates/revide/src/bridge.rs#L212-L239
[edits]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/docs/EDIT_PIPELINE.md#L44-L66
[unicode]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/docs/unicode-handling.md#L1-L31
[cli-tests]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/tests/cli_config_override.rs#L6-L39
[filetype-tests]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/tests/filetype_detection.rs#L6-L28
[replay]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/scripts/edit_replay_bench.py#L96-L137
[detach-bench]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/scripts/detach_bench.py#L119-L195
[editing-tests]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/tests/editing.rs#L9234-L9275
[paste-tests]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/headless/mod.rs#L1008-L1039
[architecture]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/tests/architecture/modules.rs#L126-L134
[sender]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/main.rs#L1083-L1114
[accumulator]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/editor.rs#L2345-L2375
[ipc]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/session_ipc.rs#L10-L26
[normalize]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/unicode_utils.rs#L20-L25
[insert]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/editor.rs#L17106-L17120
[server-input]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/headless/mod.rs#L182-L208
[undo-test]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/editor.rs#L37145-L37189
[reconnect]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/headless/mod.rs#L1217-L1295
[performance]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/docs/performance.md#L1-L42
[plugins]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/plugin_contract.rs#L1-L7
[release]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/.github/workflows/release.yml#L29-L47
[recovery]: https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/docs/SESSION_RECOVERY.md#L18-L30
