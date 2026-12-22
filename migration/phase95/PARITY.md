# Parity

Phase 9.5 starts with Red host 0.23.0. See [the first batch contract](../../phase95/contract.md), [original style and test rules](../../MIGRATION.md) and [the phase gate](../../ROADMAP.md#phase-95-acceptance). Each batch needs an independent Rust witness, explicit failure probes, held-out comparison, real terminal coverage, earlier regressions and a review of resource lifetime and input responsiveness.

## Batch C protocol revision 2

Keep the [original comparison](../../phase95c/baseline.json) and [initial interface](../../phase95c/abi.md) fixed. The following changes supersede the staging and teardown sequence after review. They affect the editor and matching worker together. The original CLI outcomes, comparison fields and file checks remain unchanged.

1. When the previous generation advertises `exports:true`, send `prepare:true` on the candidate load. Resolve modules and validate registration first. Only a two-field reply with the matching ID and `prepared:true` permits export. The original load deadline covers every step.
2. Reserve the old worker for export. Send the candidate its next ID, `op:"activate"` and the exported `state`. An explicit JSON null reaches `state_import`. A never-activated owner returns `inactive:true` in place of state. Forward that flag to skip import. Explicit reload always activates.
3. Validate the final catalog, messages and conflicts before publishing. Keep earlier commands on failure. No worker may issue new module requests after preparation. A script that mutates its own Lua variables during a successful export can observe that change if a later step fails.
4. A Lua worker can advertise `before_exit:true` in its catalog. After draining saves, send `op:"exit"` only to idle workers requesting that hook. Close other streams as in Phase 9. The worker runs deactivation on clean teardown. Forced termination may preempt cleanup.

Only three settings from the six scalar transport fields overlap the Red public settings. Lua sees `theme`, `relative_line_numbers` and `scrolloff`. GetConfig uses the frozen snapshot and the same callback queue as live requests. An independent callback starts its own task. A suspended task retains its own cancellation key. See [the regression inputs](../../phase95c/regressions_c.py).
