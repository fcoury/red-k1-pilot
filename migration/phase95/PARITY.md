# Parity

Phase 9.5 starts with Red host 0.23.0. See [the first batch contract](../../phase95/contract.md), [original style and test rules](../../MIGRATION.md) and [the phase gate](../../ROADMAP.md#phase-95-acceptance). Each batch needs an independent Rust witness, explicit failure probes, held-out comparison, real terminal coverage, earlier regressions and a review of resource lifetime and input responsiveness.

## Batch D dialogs

The [original agreement](../../phase95d/contract.md) and [initial wire format](../../phase95d/abi.md) remain frozen. The review added optional `annotation` and `search_path` strings on picker rows. A picker may supply `selection_set:true` for an explicit empty ID. A missing initial selection and an explicit empty ID have different meanings. The original 1-based row index crosses back to the worker after filtering. There is no file lookup for a search path.

The worker stages callback forms of `open_picker`, `open_input`, `open_confirm` and `open_composer`. A suspended helper and a callback compete for one pending dialog. Drain runnable work first. A second opening replaces the first silently. The worker sends a request when the active command has no other runnable work. Only the latest continuation can receive the answer. Picker item, query, status, selection and close operations apply to a staged picker before display. Post-display updates require future live handle support.

K1 checks the active command and child stream before and during the wait, then again on submission. A malformed frame, unsolicited byte or closed connection retires that worker. Normal dismissal returns the selected index, submitted text, true or JSON null. The adapter translates cancellation to zero return values for `ui.input`, two nils for `ui.pick`, false for `ui.confirm` and an empty table for cancellation callbacks. No dialog grants access to a document.

The original CLI supplies keyboard steps and renderer text. The terminal comparison waits for the complete visible set of title and expected labels, closes the dialog, reads command results and requests an independent document snapshot. It samples the status line after that request to distinguish an interim frame from completed navigation. Layout and palette are tested separately. The [terminal probes](../../phase95d/live_d.py) check highlighted items, declined actions, saved bytes, history, timeouts, focus and resize.

## Batch C protocol revision 2

Keep the [original comparison](../../phase95c/baseline.json) and [initial interface](../../phase95c/abi.md) fixed. The following changes supersede the staging and teardown sequence after review. They affect the editor and matching worker together. The original CLI outcomes, comparison fields and file checks remain unchanged.

1. When the previous generation advertises `exports:true`, send `prepare:true` on the candidate load. Resolve modules and validate registration first. Only a two-field reply with the matching ID and `prepared:true` permits export. The original load deadline covers every step.
2. Reserve the old worker for export. Send the candidate its next ID, `op:"activate"` and the exported `state`. An explicit JSON null reaches `state_import`. A never-activated owner returns `inactive:true` in place of state. Forward that flag to skip import. Explicit reload always activates.
3. Validate the final catalog, messages and conflicts before publishing. Keep earlier commands on failure. No worker may issue new module requests after preparation. A script that mutates its own Lua variables during a successful export can observe that change if a later step fails.
4. A Lua worker can advertise `before_exit:true` in its catalog. After draining saves, send `op:"exit"` only to idle workers requesting that hook. Close other streams as in Phase 9. The worker runs deactivation on clean teardown. Forced termination may preempt cleanup.

Only three settings from the six scalar transport fields overlap the Red public settings. Lua sees `theme`, `relative_line_numbers` and `scrolloff`. GetConfig uses the frozen snapshot and the same callback queue as live requests. An independent callback starts its own task. A suspended task retains its own cancellation key. See [the regression inputs](../../phase95c/regressions_c.py).
