# Phase 9 interface

## Native editor

Add `--plugin-host /absolute/path` for the trusted opt-in VM executable. Support repeated `--plugin PATH` and `--grant OWNER/COMMAND`. Neither flag works without the host. They must not be read from files. Startup loads use argument order. Commands are explicit. No auto-discovery. `--root` selects the child working directory. Resolve plugin paths against the startup directory and use the existing bounded document read (regular files only, no final symlinks). The owner is the basename without .hk or .lua. Restrict to ASCII letters, digits, underscore and hyphen, 1–64 bytes.

| Input | User-visible output for the pilot |
| --- | --- |
| `:plugin-load name.lua`, `:plugin-load observer.hk` | `Loaded OWNER`. Do not replace an existing owner with another path. |
| `:plugin-reload OWNER` | `Loaded OWNER` on success. Stage from the original path in a fresh process. On failure keep old instance and commands. |
| `:plugin-unload OWNER` | `Unloaded OWNER`. Stop and forget this owner. |
| `:plugins` | Sorted by command name, show `OWNER/COMMAND OWNER/COMMAND` or `No plugin commands`. |
| `:plugin COMMAND [key=value ...]` | Show Print messages in order joined by ` \| ` (space, vertical bar, space). Prefix warnings with `Warning: `. Also support direct `:COMMAND` when it does not shadow native commands. |
| `:agent OWNER/COMMAND [key=value ...]` | `Result: JSON` on success. Check an exact grant and the active declaration first. Never forward a denied request. |
| `:plugin-log` | Last nonempty callback batch, same messages and warnings, or `No plugin messages`. This also exposes event effects independently of write notices. |

Errors use these readable notices for stable causes. Use `Plugin command conflict`, `Plugin load failed`, `Unknown plugin command`, `Plugin command failed`, `No user grant`, `No agent declaration`, `Invalid arguments`, `Invalid result`, `Read-only violation` as applicable. A failed listener contributes `Failed: OWNER` in owner order. Update the log even on a failed batch, preserve the order of other effects. Deliver `buffer:changed` on a changed revision of the active document and `file:saved` after a successful explicit write. File payload has `file`, zero-based `buffer_index` and `document_id` (one-based file ID). The changed payload is an empty object in the pilot. Do not publish synthetic changes on navigation or startup. Use ordered subscription delivery. A new or reloaded plugin cannot handle an event queued for an older generation. No test-specific CLI or candidate adapter. Tests use real terminals.

## VM process

Use one local child per owner with existing `host/child-start(path,root,1)` and Content-Length framed pipes. This is a message protocol, no JSON-RPC. Send a JSON object with an integer `id` (1 upwards). Only one request in flight per worker. Each response carries the same id. Match before publication. Keep input responsive, bound request count, bytes, owner count and timeout (at most 4 seconds per active request), reap processes on exit and failure, reject malformed output and late replies. A busy command may be refused explicitly. Deliver event batches in owner order. Never give the script a live editor handle.

```json
{"id":1,"op":"load","owner":"demo","language":"lua","source":"..."}
{"id":1,"commands":[{"name":"SayHello","agent":false,"arguments":true}],"events":["file:saved"]}
{"id":2,"op":"command","name":"SayHello","args":"name=Felipe","info":{"buffers":[{"id":1,"dirty":false}]}}
{"id":2,"effects":[["Print","Hello, Felipe"]]}
{"id":3,"op":"event","name":"file:saved","payload":{"file":"/path/doc","buffer_index":0,"document_id":1}}
{"id":3,"effects":[["Print","saved"]]}
{"id":4,"op":"agent","name":"CountBuffers","args":"dirty=true","info":{"buffers":[{"id":1,"dirty":false}]}}
{"id":4,"result":0}
{"id":5,"error":"Invalid arguments"}
```

Language values are `lua` and `hk`. The host returns unique event names even for multiple handlers. Callback replies have an effects array of pairs with kind Print or PrintWarning. A failed command or event can include effects emitted before the error. An agent reply must have no effects. Worker failures use the notices above. Never copy unchecked control characters into the terminal. K1 owns visible registration, conflict checks, subscriptions, generation lifetime, grants, snapshot filtering and all editor effects. VM adapters own script execution, declaration extraction, argument/result typing and a second read-only barrier. The agent snapshot contains only buffer id and dirty for every open document. It does not include filenames, text or environment. No agent command persists state. All normal commands share their generation's state.
