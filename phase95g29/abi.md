# G.29 · Opt in to ignored project files

Extend [the existing picker](../phase95g28/abi.md). The original guest and ordinary scanners stay unchanged.

## Authorization and state

- Add `--grant-project-ignored OWNER/COMMAND` requiring the matching `--grant-project-search` for that explicit startup Lua owner and command. Reject malformed, duplicate and mismatched grants. Maintain the restricted project sequence even without navigation. No permission implies any other grant.
- Only a granted worker load carries top-level `project_ignored:true`. Never accept authorization from the guest, settings or preferences. Keep the previous shapes when absent.
- Store the exact same four boolean fields under filters. Add a sibling owner field `project_ignored_command` like `project_hidden_command`. Require a valid marker for ignored=true. Reject untagged true, malformed flags and follow=true. Mask ignored to false unless the marker matches the exact current grant. Access to the marker and filters must respect the existing reserved storage checks. Keep unrelated storage, both histories and hidden and regex masking intact.
- Alt-I commits ignored with its own marker. Other changes preserve the saved ignored value even if masked. A confirmed F6 always restores regex and clears each authorized visibility flag, leaving ungranted preferences masked. Alt-I must preserve masked literal and hidden values. With both grants, rapid reset then Alt-I must clear hidden and restore regex. Session-only unless --plugin-state is present. No writes on cancellation, stale callbacks or conflicts.

## Picker protocol

- When granted add only `ignore:{"key":"Alt-i","action":"toggle_ignored","label":"Toggle ignored"}` and `ignored:bool` to params.project_search. Require the exact existing `reset` descriptor if either visibility grant is present. Only the hidden grant sends the G.28 `visibility` descriptor and initial `hidden` field. No toggle or regex without Alt-R permission. Reject foreign or malformed bindings, flags and mismatches.
- With either visibility grant, use the G.28 filter event and ProjectToggle reply, including the hidden boolean (strictly false when no hidden grant). With the new grant both also require `ignored`, the expected resulting boolean for every action. Accept `toggle_ignored` only with this grant. ProjectSearch timer replies include `ignored` only with the new grant, `hidden` only with the G.28 grant. All other events unchanged. Legacy toggle only without both visibility grants.
- Decode ESC then lowercase i and CSI 105;3u as Alt-I in the authorized project picker. Keep Tab, Ctrl-I and Alt-H independent. F6 is available with either visibility grant. Keep help concise. Status badges in order literal, +hidden, +ignored. Preserve original Lua action metadata, proposals, query, preview, history and request IDs. Immediately retire stale rows, selection, scans and exported privileged panels when filters change. No scan for empty queries. Validate current owner, worker, grant, identity, deadline, query and sequence before persistence, display, scanning, opening or exporting.
- K1 owns the filter plan, permission decisions, saved state, rows and open targets. Preserve the original keyboard and mouse safety checks across exported panels and all destinations. No link following, Alt-F, Ctrl-E, session restore or broader root.

## Native boundary

The coordinator supplies `red_project_scan_with_filters` with identical arguments to red_project_scan followed by `ignored:i32`, and `red_project_read_with_filters` with identical arguments to red_project_read_filtered followed by `ignored:i32`. Each flag must be 0 or 1. For project scans carry both booleans through the host-owned query, stamp, result and panel. Revalidate authority before opening. Use the same visibility for scan and reopen. Only ignored=1 bypasses ignore file processing, including at the root. Never bypass private paths and identities, metadata, symlinks, hard links, nonregular files, UTF-8 or size checks. Keep the prior native entry points for compatibility. Add idiomatic K1 tests, help and version.
