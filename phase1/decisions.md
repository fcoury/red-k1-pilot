# Phase 1 mapping decisions

The [agreement](contract.md) controls this trial. All Red locations refer to [the pinned revision](https://github.com/codersauce/red/tree/705bf1bd203f49d99aeedd9468bad19a1ffa54bd).

| Source obligation | Port rule | Evidence |
| --- | --- | --- |
| [Sender](https://github.com/codersauce/red/blob/705bf1bd/src/main.rs#L1083-L1114) measures UTF-8 bytes | K1 selects plain, nonfinal and final kinds and byte lengths. A validated UTF-8 slice can end just before any scalar. The adapter materializes the chosen slices for Red. | P01–P03 |
| [Owner](https://github.com/codersauce/red/blob/705bf1bd/src/editor.rs#L2345-L2376) accepts chunks, defers edits and transfers the final text | The owner keeps a single peer across input events. K1 owns appended bytes across frame resets. Handoff to the consumer must finish before releasing the joined backing store. The Rust adapter returns an empty snapshot on a wait reply. | P04, P08 |
| Appearance preserves pending text. [Lost attachments](https://github.com/codersauce/red/blob/705bf1bd/src/headless/mod.rs#L55-L70) and other events discard it. | Map appearance to A, ordinary input and disconnect to R, full paste to P. On an incompatible reply, fail the trial. Do not reuse a failed peer. | P05, P07 |
| The [aggregate limit](https://github.com/codersauce/red/blob/705bf1bd/src/session_ipc.rs#L10-L18) is inclusive and independent of the frame limit. | Compare the incoming length with the remaining budget before allocating. Discard the entire pending allocation on cancellation or overflow. Preserve Rust's error text. Wire validation and client disconnect stay with Red. | P06, P09 |
| [Insert mode](https://github.com/codersauce/red/blob/705bf1bd/src/editor.rs#L17106-L17120) normalizes after assembly | K1 runs N on the entire raw paste. Rust handles an empty result, actions, edits, display, history and notifications as before. Keep this operation separate from prompt handling. | P01, P03, P08 |
| [Rust normalization](https://github.com/codersauce/red/blob/705bf1bd/src/unicode_utils.rs#L20-L25) can borrow until the caller requests ownership | The timing endpoint in each implementation is a complete normalized result independent of its source. Hold the assembled input through the timestamp in both. Report IPC and output transport separately. | Three timed workloads |

## Scope of the host

The generated Rust host lives under `.work/phase1/host`. It uses the same diagnostic hooks as the frozen probe. [stage.py](stage.py) replaces the splitter body in the CLI and its probe copy, the pending owner and input dispatch, and the single insert-mode normalization site. [peer.rs](peer.rs) converts between Rust's transport and the K1 trial protocol. The existing socket service, terminal event handling and editor remain Rust. The adapter starts a persistent assembler per core and separate one-shot splitter and normalization processes. These choices prioritize observation and clean ownership over integration speed. Do not ship this synchronous adapter.

## Measurement boundaries

The Rust timing control compiles a synchronous loop from the pinned byte boundary, append, limit and normalization source excerpts. It bypasses asynchronous transport, retaining the Rust copy and growth policies. K1 uses the same split, receive and normalization functions as the standalone component with preallocated scratch space. The two processes own equivalent preloaded inputs. Application-visible equality still depends on the unchanged Phase 0 comparator. The round-trip timing includes the benchmark wire response and excludes editor startup and rendering.
