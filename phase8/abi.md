# Native service port and test protocol

The coordinator implements the following functions in the static `redhost` library. Use K1 extern bindings in `src/cli/`. Paths are temporary NUL-terminated strings. Returned handles are nullable raw pointers, owned until their respective stop/close call. No buffer escapes to the native side. Use one child per service. No process starts without an explicit user-supplied absolute executable path. Default search root is the working directory. Use absolute paths for workspace root and file URIs.

| Symbol | Parameters, K1 types | Result |
| --- | --- | --- |
| red_root | path `*u8`, destination `ptr`, capacity `size` | `i32` absolute directory byte count excluding NUL, negative error |
| red_walk_open | root `*u8` | `ptr` or null |
| red_walk_next | walk `ptr`, destination `ptr`, capacity `size` | `i32` byte count of relative filename excluding NUL, 0 end, -2 yield, -1 error |
| red_walk_close | walk `ptr` | void |
| red_child_start | absolute path `*u8`, working directory `*u8`, LSP flag `i32` | `ptr` or null |
| red_child_send | child `ptr`, bytes `ptr`, length `size` | `i32` 0 queued or negative error |
| red_child_read | child `ptr`, destination `ptr`, capacity `size` | `i32` positive length, 0 pending, -5 successful empty formatter output, -1 I/O or framing failure, -2 overflow, -3 unsuccessful process exit, -4 closed server |
| red_child_stop | child `ptr` | void |
| red_millis | none | `u64` monotonic milliseconds |

The walker skips hidden paths, symbolic links and non-regular files. It honors simple root .gitignore, .ignore and .rgignore patterns. K1 reads files, matches literal strings and owns navigation. Walk order is deterministic per directory. Sort results by relative path and line before publishing them.

The port copies all queued input. Formatter mode receives one raw input and closes its stdin, then returns the complete raw output only after a successful exit. LSP mode accepts JSON message bodies without headers. The port adds/removes Content-Length and handles partial nonblocking reads and writes. The queue is capped at 8 MiB, messages at 4 MiB, formatter output at 512 KiB. A small result buffer produces overflow, never truncation. Poll services without blocking input. The host supplies a 10–30 ms timeout on `red_next` while services need attention. Avoid redrawing unchanged idle frames. Send shutdown/exit for servers before stopping them. Stop always closes pipes and reaps the child.

## K1 comparison adapter

The translator provides a separate `migration/drivers/language` executable importing the same K1 implementation as the app. It has no case identifiers or reference data. Use positional CLI arguments.

- `syntax FILE` reads UTF-8 stdin. Print one line for each colored range as four space-separated decimal integers, start byte, exclusive end byte, packed RGB and flags (bold 1 and italic 2). Uncolored bytes need no output. Duplicated equivalent ranges count once. Use Red's dark theme.
- `search QUERY` searches the current working directory. Print one line per hit with four tab-separated fields, relative path, zero-based line, start byte and exclusive end byte within the line. Use the same matcher and traversal as the interactive command. `cancel QUERY` cancels before completion and prints no hits.
- The coordinator uses actual terminal sessions for formatter and LSP paths. Support `--root DIR`, `--formatter PATH`, `--lsp PATH`, `:grep PATTERN`, `:cn`, `:cp`, `:format`, `:diagnostics` and `:cancel`. Navigate to the first matching line on successful grep, then one matching line at a time. Include `1/COUNT` or equivalent in the notice. Use clear notices containing “format” for format success, unchanged text and errors, and “cancel” for cancellation. Support full and incremental sync via the server capability. Never dispatch an external edit as typed keys.
