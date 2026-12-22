# Terminal and file port

The executable links a local static library named `redhost`. The K1 declarations use `ns(lib("redhost"))` and `fn(extern("red_..."))`. All calls are synchronous. Only the raw terminal and signal state live across calls. All byte lengths use K1 `size` and C `size_t`. A path is a NUL-terminated UTF-8 `*u8` with no internal NUL. Validate input in K1 before calling. Buffers are disjoint byte spans and remain owned by the caller. Never retain a pointer beyond a call.

| C symbol | K1 argument types in order | Return value (i32) |
| --- | --- | --- |
| `red_enter` | none | 0 on raw mode success, negative on failure |
| `red_leave` | none | 0 on restored terminal, negative on failure |
| `red_size` | none | columns × 65536 + rows, zero when unavailable |
| `red_next` | timeout in ms as i32, -1 waits | byte 0–255, -1 timeout, -2 resize, -3 EOF or termination signal, -4 input error |
| `red_path` | path, ptr out, size capacity | bytes of absolute path (excluding NUL) or negative file error. Use 4096 bytes of output capacity. The parent must exist. |
| `red_same` | two paths | 1 for the same existing file or matching name, 0 otherwise. Compares device and inode for existing regular files and checks volume case sensitivity for missing names. |
| `red_load` | path, ptr out, size capacity | bytes read or negative file error. Refuses a final symlink. A missing file is distinct from an empty file. |
| `red_load_config` | path, ptr out, size capacity | Same bounded regular-file read, allowing a symlink for read-only settings. |
| `red_store` | path, ptr bytes, size length, ptr expected, size expected-length, i32 policy | 0 on success or negative file error. 0 creates only, 1 replaces if stored bytes match expected, 2 permits explicit force. |

File errors are -1 I/O, -2 missing, -3 too large, -4 non-regular file, -5 unsafe link destination, -6 locked, -7 permission denied, -8 file changed or missing after open, -9 new destination exists. Do not clear dirty state after an error. New files start with LF in the editor. Existing empty files have zero bytes. Config files use `red_load_config` without calling `red_path`.

The K1 host owns the alternate screen, cursor, bracketed paste sequences and terminal output via `std/fd`. Render a complete initial frame, then update changed rows. End **every frame** (including initial and no-op) with the synchronized output reset sequence ESC [ ? 2026 l. Always restore cursor, screen, wrapping, paste and attributes and call `red_leave` on exit, including error paths. Use the installed `std/sys/parse-main-args` with `fn main(argc: u32, argv: ptr): i32`.
