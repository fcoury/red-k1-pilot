# G.6 independent review

The 12 visible journeys and the initial 12 extra comparisons passed on draft `33cde31`. Two independent readers used their own temporary homes, frozen executables and both original profiles. Each tried to refute the other's observations. The coordinator reproduced all four findings. No material report was refuted.

| Confirmed observation | Repair | Repeat |
| --- | --- | --- |
| An empty string token is valid in Red. K1 discarded it. | Accept a safe string including the empty string. Keep numeric and string keys distinct in the host. | regressions_p.py empty-token |
| Red accepts decimal strings such as `049`, `+50` and `50.`. K1 treated these as JSON syntax and lost the entire event. | Normalize bounded decimal strings before a single numeric parse. The supported percentage range remains 0–100. | zero-pad, signed, trailing |
| With reports and new work together, Red defers reports until a matching begin or end or the end of the read batch. K1 reversed the rows for report A then begin B. | Coalesce reports for one bounded drain and respect per-token barriers. Preserve separate deliveries. | ordering, plus src/plugins/progress-tests.k1 |
| A 4,082-byte title and the default prefix form a 4,097-byte line. Lua already retained that title when the worker rejected the drawing. Later tasks stayed hidden. | Validate the composed text, keep a whole-grapheme suffix within the byte limits in the worker, then clip by terminal cells in K1. The host still rejects oversized wire data. | composed-4081, composed-4082, composed-4096 and channel_p.py bounded-drawing |

See Red's [progress type](../reference/src/lsp/types.rs#L70), [event drain](../reference/src/editor.rs#L10022) and [unchanged script](../reference/plugins/fidget.lua#L132). The [terminal suite](live_p.py) tests queue pressure, a failed and successful reload, removal, grant checks and a dead worker. Real stdin and stdout carry both LSP messages and plugin callbacks through separate child processes.

A producer disappearing is different from the guest worker disappearing. When a server disconnects without sending an end, both original profiles and both K1 profiles can keep the task spinning. Neither editor knows which work finished. Keep this inherited limitation explicit. Unloading the owner removes the overlay and timers. The comparison covers completion, cancellation of the owner's animation and delayed removal, not a user command to cancel remote work.
