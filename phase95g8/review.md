# G.8 independent review

The draft at `2e5dc1a` matched the 13 public journeys in all four builds. The two readers independently exercised the frozen binaries, tried to refute the other's results and reproduced the coordinator's long-name finding. The coordinator checked both profiles. All material reports were confirmed.

| Finding | Outcome and repair |
| --- | --- |
| Worker exits after selection | A descendant retained the pipe and sent the correct target after its parent exited. The editor accepted the jump. Check live process identity at symbol request, delivery, modal interaction and the final navigation boundary. [The controlled peer](proxy_z.py) tests both the small and incremental paths. |
| Page Down and scroll | At 80 × 24, Page Down should select row eight. Down eight times then Up should leave items 2–8 visible with item 7 selected. K1 ignored paging and scrolled up unnecessarily. Retain the list's top while the selection stays visible. |
| Truncated count | Red shows `Loading 0/4097 symbols`, then `Loading 64/4096 symbols`. The draft reported 4096 too early. The private adapter projects the original total on the initial message because K1 sends only the retained prefix to Lua. Check the initial terminal byte stream as well as the final notice. |
| Long names | 2,350-byte names fit the 512 KiB display frame. Copying the Lua selection records required a larger private buffer. Allow up to 2 MiB for a private group of at most 64 symbol rows after a successful document request. Keep the wire limit unchanged. Preserve the left edge of clipped names. Test both 64 and 65 entries. |

The [additional terminal journeys](regressions_z.py) exercise these differences and the 4096-entry boundary. The [worker protocol checks](channel_z.py) require all updates in order. The [live probes](live_z.py) deliberately hold responses while typing, canceling or selecting. A test gate could observe the worker marker just after sampling an older screen. The check now waits for both the independent marker and the exact expected loading status.

The earlier [G.7 check](../phase95g7/live_y.py) treated 65 rows as an error. The [adapter](previous_z.py) reruns its 36 unaffected checks and requires an actual jump on that 65-row response. The G.7 source, reports and checkpoint remain intact.
