# G.9 review of 0716e79

The 15 public journeys passed on every draft build. Two independent readers exercised both Rust and K1 profiles, then tried to refute the other's results. The coordinator reproduced the material cases. No finding was refuted.

| Confirmed difference | Reproducer in the original picker | Repair or decision |
| --- | --- | --- |
| Ctrl-J and Ctrl-K | Ctrl-J accepted the current selection in K1. In Red the picker stayed open on the next row. Down followed by Ctrl-K left the wrong row selected. | Keep CR for acceptance. In symbol pickers, dispatch Ctrl-J and Ctrl-K as movement. Other input contexts retain the previous behavior. |
| Ctrl-D and Ctrl-U | For 19 entries at 80 by 24, Rust moves seven rows per page. K1 ignored both shortcuts. | Use the same page controls as Page Down and Page Up. |
| Empty Backspace | After initial results, press Backspace on the empty prompt, wait, then enter `pri`. K1 omitted the second empty query. | Notify the handler even if Backspace leaves the prompt empty. |
| Long row | With a label of `register_workspace_symbol_provider`, K1 dropped the `registration` annotation in favor of the complete path. | Measure column widths across filtered rows. The workspace picker preserves the annotation and clips the filename detail, as in Red. Document symbol coordinates retain their higher priority. |
| Escape and server errors | Rust ignored late replies and displayed the server's error. K1 additionally canceled the request and hid the raw text. Both recovered on a later query. | Retain cancellation and generic server errors. A language server can include unapproved paths in a message. |
| Nested file status | Both previews showed `lib/unit.rs:5:4` and both editors opened the same file. K1 showed the basename in its status bar. | Keep the existing K1 status format. Verify the full picker path, actual document text and cursor separately. |

The [controls](controls_w.py) check the four movement keys, annotation, spinner and repeating the empty query. The [relay](peer_w.py) holds or corrupts real guest replies so the [live checks](live_w.py) can exercise a pending selection, cancellation and loss of the worker. The [additional comparisons](regressions_w.py) cover local filtering, batches, duplicate names, nested paths, Unicode and old results arriving after the latest query.

The original [query callback](../reference/plugins/lsp_symbols.lua#L173) cancels the old timer and invalidates the previous request immediately. The [picker](../reference/src/ui/picker.rs#L2395) measures every matching row. In the pilot those measurements belong to [dialog layout](../src/plugins/dialog-layout.k1). The architecture check caught an earlier placement in the renderer and passed after the move.
