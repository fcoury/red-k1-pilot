# Package and worker interface

## Editor commands and grants

Support `--plugin DIR`, `--plugin DIR/red-plugin.toml` and `:plugin-load DIR` alongside loose files. Add repeatable `--plugin-dir DIR` to scan direct nonhidden children containing red-plugin.toml, in bytewise name order. These flags require an explicit trusted `--plugin-host`. Never scan implicit locations. Keep the 16-owner limit. Reject conflicting origins with the same ID, changes of ID or engine on reload, and duplicate command names. Preserve the old generation and its commands on failure. A package owner is the manifest ID, independent of folder or entry names. The existing exact grants for agent tools, documents and workspace access follow that ID. Do not infer grants from package contents. Use the existing notices `Loaded OWNER`, `Unloaded OWNER`, `Plugin command conflict`, `Plugin load failed` and `Unknown plugin command`. Continue independent startup loads after an error. Retain `:plugins`, `:plugin-log`, reload, unload and direct commands.

An optional `--plugin-state PATH` selects a private, versioned state file, never the editor config. Default is session-only. Keep JSON data per owner across reload and unload. Persist successful writes atomically using existing checked file operations. Reject invalid existing data and conflicts without overwriting it. Disallow collisions with open editor files. Bound total storage to at most 512 KiB. Never persist grants. No unrequested files or directories.

## POSIX adapter

The coordinator adds these entries to redhost. K1 declares the extern bindings and owns handles. All paths are UTF-8, NUL terminated. Buffers never escape. Close every directory on all success, cancel, replacement and error paths.

| Function | Result |
| --- | --- |
| `red_package_open(path: *u8): ptr` | Owned handle to an explicit directory or null. Refuses a symlink as the directory leaf. |
| `red_package_read(handle: ptr, relative: *u8, out: ptr, cap: size): i32` | Read a regular file beneath the pinned directory. Reject dot, dot-dot, absolute paths, links, nonregular sources and overflow. Byte count or negative error. |
| `red_package_close(handle: ptr)` | Close the directory. |
| `red_package_discover(path: *u8, out: ptr, cap: size): i32` | Newline-separated names of direct package directories, no trailing newline. Sorted, max 16 names. Nonnegative byte count, negative error on invalid directory or overflow. Allocate 8192 bytes. |

## Staging

Use the existing framed channel with monotonically increasing request IDs per worker. New workers begin without document, editor or storage rights. A stage must have a deadline. A directory load opens a root handle and reads red-plugin.toml (64 KiB). Send `{"id":1,"op":"manifest","source":"..."}`. The worker parses the manifest and retains it for the load. It returns `{"id":1,"owner":"demo","entry":"src/main.lua","language":"lua"}` or `{"id":1,"error":"Plugin load failed"}`. Language is lua or hk. Validate the ID independently using lowercase [a-z0-9_-], 1–64 bytes. Use the root handle to read the entry (512 KiB) and record the original reload path. Determine Lua authority from the engine, including directory packages.

Use the Phase 9 load request on this child with its next ID. For loose files no manifest step is needed. Include `config` containing safe scalar values (theme filename, scrolloff, relative_line_numbers, wrap, tabstop, shiftwidth), `discovered` boolean and optional `state` from the old Lua generation. Loose scripts may have an adjacent module directory (name.lua uses name/, init.lua uses its parent). For packages only the package root is the module root. The worker must receive file contents via K1, never open source paths itself.

During load the VM can send `{"id":2,"module":"lib.words","call":1}`. The ID matches load, calls count up from one. Only respond during staging. Validate dotted components of nonempty ASCII letters, digits or underscore, total 128 bytes. Map to lib/words.lua. Reply `{"id":2,"call":1,"source":"..."}` or `{"id":2,"call":1,"error":"Plugin load failed"}` on the same stream without changing the ID or timeout. Maximum 256 modules, each 512 KiB, combined sources up to 8 MiB. No script requests after commit. Close the source handle when staging ends.

The final reply is the existing commands/events catalog. Optional `exports:true` means the generation implements state_export, optional `effects` holds validated activation messages (ordinary Phase 9 effect pairs). Commit effects to the plugin log only on successful activation. The load notice wins. Retain support for the original three-field replies and fake probes. Preserve the fault handling of malformed output and stale IDs.

## Reload and teardown

Before loading a replacement for a generation advertising exports, request `{"id":N,"op":"export"}` from the old worker. A successful response is `{"id":N,"state":<JSON>}` (up to 64 KiB). Pass the state into the candidate load and let the worker run activate then state_import. Prevent normal polls from stealing the export reply or using the same stream concurrently. It is acceptable to reject reload of an export-capable owner with a pending call as busy. Keep nonexporting hot reload during a pending call working. Discard the candidate on any failure. The worker handles deactivate on EOF. For clean shutdown send `{"id":N,"op":"exit"}` to idle workers before closing, allowing before_exit then deactivate. The worker sends no exit reply. Only local, bounded teardown is in scope.

## Configuration and storage

The VM uses the K1-provided config snapshot for `red.configure`, `ctx.config.read` and `ctx.config.get`. Do not send arbitrary settings or plugin grants. For Lua commands use the existing nested frame envelope with methods `GetStorage` (params `{"key":"x"}`) and `SetStorage` (params `{"key":"x","value":...}`). K1 selects the owner from the authenticated generation. Accept only ordinary Lua command invocations, never agent calls, listeners or a caller-supplied owner. No workspace or document grant is required for private storage. Return `{"ok":true,"value":{"value":...}}` for reads, JSON null for a missing key, and `{"ok":true,"value":null}` for writes. A failure returns ok false and a readable error. Keep the earlier 32-call limit, 3-second request timeout and existing frame bounds.
