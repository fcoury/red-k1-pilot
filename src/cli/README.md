# Native terminal application

Start at [main.k1](../main.k1). The command-line parser resolves settings and opens buffers before it enters raw mode. The interactive loop reads one event, updates the workspace and paints the next grid. Ctrl-Q checks all buffers for edits before quitting.

## Build and run

This phase targets Apple Silicon macOS. Use K1 v2026.12.02, Rust/Cargo 1.99.1 and Apple Clang. From the repository root in fish, run

```fish
env -u NO_COLOR ./scripts/build.sh
./bin/red-k1 --help
./bin/red-k1
./bin/red-k1 src/editor.k1 src/app.k1
```

The [build script](../../scripts/build.sh) compiles the [Unicode bridge](../../native/unicode.rs) and [regex matcher](../../native/search.rs) into a static archive using the [locked dependencies](../../native/Cargo.lock). K1's [module setup](../build.k1) builds the [POSIX port](../platform/host.c) and links the native executable. The Rust Red checkout and Python are needed only for comparison testing. Use `--debug` on the build script for a debug executable.

## Commands

| Input | Result |
| --- | --- |
| `i`, Escape | Start or end an insert. Paste in Insert mode for one undoable edit. |
| `u`, Ctrl-R | Vim undo and redo. Helix uses `u` and `U`. |
| `gg`, `G`, `16G` | Jump to the first, last or numbered line in Vim Normal mode. |
| `:w`, `:w name.txt` | Write the current file or save under a new name. |
| `:w!`, `:w! name.txt` | Explicitly allow overwriting a changed file or existing destination. |
| `:wq` | Save this buffer and quit if every buffer is clean. |
| `:q`, `:qa`, Ctrl-Q | Check for unsaved edits and quit. In the [authorized project picker](#export-project-search-results), Ctrl-Q exports results. |
| `:q!`, `:qa!` | Discard **all** unsaved edits and quit. |
| `:e name.txt`, `:e!` | Open or select a path, or discard edits and reload the active file. |
| `:bn`, `:bp` | Select the next or previous open buffer. |
| `:split`, `:vsplit other.txt` | Open a second Vim pane, optionally showing a different file. |
| Ctrl-W then `w`, `:close` | Change focus, or close one pane while keeping the buffer. |
| `/pattern`, `?pattern` | Search the current Vim buffer forward or backward, including unsaved edits. |
| `n`, `N`, `*` | Repeat, repeat in reverse or search the word under the cursor. |
| `:noh`, `:nohlsearch` | Clear the highlight while keeping the committed pattern. |
| `:grep text` | Find literal text in the workspace and visit the first matching line. |
| `:cn`, `:cp` | Visit the next or previous matching line. |
| `:format` | Request formatting for the current document. Review and save with `:w`. |
| `:diagnostics` | Show the current language server's diagnostic count and messages. |
| `:cancel` | Cancel pending search or formatting. |

Use a terminal at least 48 columns by 10 rows. The grid is capped at 240 × 100. The editor retains the Phase 6.5 Vim and Helix subsets. Use `--vim` or `--helix` to select a mode and `--` before filenames starting with a dash.

## Search the active buffer

Use `/` or `?`, edit the draft with Left, Right and Backspace, then press Enter to commit or Escape to restore the starting view. Search wraps around the file, ignores empty matches and uses case-sensitive regular expressions. Use `2n` or `2N` to advance two matches. `*` uses the keyword under the cursor as the next search term.

[Try the bundled plugin](../../README.md#search-inside-a-buffer) to clear highlights on ordinary movement or Insert. With plugins off, highlights stay visible until you clear them. A new search can restore them. Only the active pane shows the matches. Search supports up to 4,096 pattern bytes in a file up to 512 KiB. A soft 250 ms limit between groups of matches stops costly scans without accepting a partial result. See [the limits](../../reports/phase-9.5-g-2/README.md#limits-and-rollback) for large counts and delayed callbacks.

## Settings

[Settings](settings.k1) read the supported single-line root values in `$XDG_CONFIG_HOME/red/config.toml`, falling back to `~/.config/red/config.toml` when XDG_CONFIG_HOME is unset. Use `--config PATH` to choose a file. Run `./bin/red-k1 --check-config` to validate the supported settings without opening a terminal. Tables, language-specific overrides, arbitrary theme files and general TOML syntax are outside the pilot.

The default config and `--config` can point through a symbolic link to a regular UTF-8 file up to 512 KiB. Red only reads these settings. Opening a symlink as an editable document or saving to one still fails.

```toml
editing_model = "vim"
theme = "red.json"
wrap = true
scrolloff = 3
mouse_scroll_lines = 3
relative_line_numbers = false
breakindent = true
tabstop = 4
shiftwidth = 4
softtabstop = -1
expandtab = true
smarttab = false
```

The two built-in palettes are `red.json` and `red-light.json`. The editor recognizes K1, Rust and JSON by file extension. Other files use the plain-text style.

## Workspace and language tools

To search just the application sources, run the following from the repository root.

```fish
./bin/red-k1 --root src src/editor.k1
```

Type `:grep fn update` and press Enter. Search reads saved files under the chosen root, which defaults to the startup directory. File arguments still resolve against the startup directory. Lowercase queries ignore ASCII case. An uppercase letter requests an exact case match.

Search skips hidden paths, links, binary files and files above 512 KiB. It reads simple patterns from `.gitignore`, `.ignore` and `.rgignore` at the root. Results stop at 500 matching lines and 256 occurrences per line. Navigation skips matches that have changed in an open buffer. Run the search again after saving to refresh the results.

No language service starts by default. Pass an absolute executable path to opt in. Choose programs you trust with the workspace and its contents. The examples below assume you have selected your own local executables.

```fish
./bin/red-k1 --formatter /absolute/path/to/formatter sample.rs
./bin/red-k1 --lsp /absolute/path/to/language-server sample.rs
```

The formatter reads UTF-8 from stdin and writes the formatted document to stdout. Use a wrapper executable if it needs arguments. With both flags set, `:format` prefers the external formatter. Otherwise the editor can request whole-document formatting from the server. The language server uses standard input and output for JSON-RPC. It negotiates full or incremental sync and publishes diagnostics. By default it follows the active document. [Split symbol mode](#symbols-in-split-panes) can synchronize two authorized documents at once. Changing the document or switching buffers invalidates a pending formatting request. A successful edit is one undo step. The editor never saves it automatically.

Press Escape in Normal mode or use `:cancel` to stop pending work. Formatting and server startup each have a four-second timeout. Saving while the server starts queues a notification. If you quit immediately after saving, Red can wait for the rest of that startup window to deliver it. The write to disk completes independently.

## Plugins

Use [the example invocation](../../README.md#try-a-plugin) to enable the optional worker. Its [build script](../../scripts/build-plugins.sh) expects the pinned `reference/` tree to compile the Husk engine. The worker uses vendored Lua 5.5. Both engines are independent of the installed Red application.

| Input | Behavior |
| --- | --- |
| `--plugin-host /absolute/path` | Choose a trusted worker executable. Without it the editor starts no plugins. |
| `--grant-search OWNER` | Include the search term in that Lua owner's search events. The term can include private buffer text, especially after `*`. |
| `--grant-viewport OWNER` | Let one explicit Lua startup script read and decorate visible lines in the focused pane. |
| `--grant-progress OWNER` | Let one explicit Lua startup script receive language server progress and draw a bottom overlay. |
| `--grant-inlay-hints OWNER` | Let one startup Lua script request visible hints and draw end-of-line labels in the focused pane. |
| `--grant-breadcrumbs OWNER` | Let one explicit startup Lua script display the active file’s path in a top row. |
| `--grant-split-breadcrumbs OWNER` | Include both visible panes in that script’s window snapshots and display a file trail above each. |
| `--grant-split-symbols OWNER` | Add read-only symbol trails for eligible startup files in both views. Requires the two file trail grants. |
| `--grant-split-jumps OWNER` | Focus a pane by its header and jump to visible symbols. Requires all three split symbol and file grants. |
| `--grant-breadcrumb-symbols OWNER` | Let the same bar owner read the active file’s symbol outline from the configured language server. |
| `--grant-breadcrumb-jumps OWNER` | Enable mouse clicks on symbols in the active file. Requires `--grant-breadcrumbs` and `--grant-breadcrumb-symbols`. |
| `--grant-project-search OWNER/COMMAND` | Let one startup Lua command search saved files and show or hide matching lines in the preview. |
| `--grant-project-toggle OWNER/COMMAND` | Allow Alt-R to change and save the matching mode for the same project search command. |
| `--grant-project-open OWNER/COMMAND` | Open a verified final result and browse this project’s prior searches. Requires the same project search command. |
| `--grant-project-split OWNER/COMMAND` | Open a verified match below or on the right. Requires both project grants for that command. |
| `--grant-symbols OWNER/COMMAND` | Let one command request the active file's symbols and navigate to the selected row. |
| `--grant-workspace-symbols OWNER/COMMAND` | Let one command search symbols in existing startup buffers under the root and navigate to a selection. |
| `--grant-references OWNER/COMMAND` | Find uses of the symbol under the cursor and navigate among authorized startup buffers. |
| `--plugin path.lua`, `--plugin path.hk` | Load a single-file script at startup. Repeat for multiple scripts. |
| `--plugin DIR`, `--plugin DIR/red-plugin.toml` | Load an explicit package at startup. The manifest ID owns its commands. |
| `--plugin-dir DIR` | Discover nonhidden direct child packages in bytewise name order. Repeat for additional roots. |
| `--plugin-state FILE` | Persist owner data in a private file. The default is session-only. |
| `--grant-restore OWNER` | Permit one explicitly selected startup Lua plugin to restore saved files from the current directory. |
| `--grant-session-save OWNER` | Permit one explicit startup Lua plugin to record clean file positions on an accepted quit. |
| `:plugin-load path` | Load a script or package at runtime. A loose script uses its filename stem as owner. |
| `:plugins` | List commands with owners, sorted by command name. |
| `:plugin SayHello name=Felipe` | Run a command with named arguments. You can also use `:SayHello name=Felipe` unless a built-in command owns the name. |
| `:plugin-reload owner` | Stage a replacement. If it fails, the old commands remain available. |
| `:plugin-unload owner` | Drop registrations and stop the worker for that owner. |
| `:plugin-log` | Show the last nonempty batch of command or event messages. |
| `--grant buffers/CountBuffers` | Allow one declared local Lua agent command. Repeat for more grants. |
| `--grant-documents edit/MarkDocument` | Give this ordinary Lua command access to the active document. Repeat for more commands. |
| `--grant-history agent/AgentHistory` | Let the trusted startup script inspect changes in named open files through the [read-only view](#read-only-edit-history). |
| `--grant-git-status git/GitDashboard` | **Fixture only.** Run one fixed local [status read](#read-only-git-status) in the G.34 demo. |
| `--grant-workspace workspace/PeekBuffer` | Give this ordinary Lua command access to editor state and all open documents, including unsaved text and edits. |
| `:agent buffers/CountBuffers dirty=true` | Run the example tool in a fresh VM and show its JSON result. |

Choose trusted scripts and a trusted worker. The editor starts a separate process per plugin without an OS sandbox. Lua agent tools require both a literal `agent = true` and an exact user grant. Their snapshot contains buffer IDs and dirty flags only. The worker rejects editor effects during tool calls. No live model or account is involved.

The pilot supports `Print`, `PrintWarning` and [editor events](../plugins/events.k1) for startup, resize, file operations, edits, cursor movement, mode transitions and panes. Save handlers receive the path, zero-based buffer index and document ID. Ordinary callbacks share state until unload or successful reload. An event reaches listeners in order. A slow listener may delay later callbacks. The editor continues processing keys and retires an unresponsive worker after three seconds per active request.

Use regular UTF-8 script files up to 512 KiB. Paths resolve from the startup directory. Loose script owners can use ASCII letters, digits, underscores and hyphens. The pilot supports 16 active plugins, 128 commands per owner and 64 grants per grant type. Agent write tools and persistent UI resources remain open.

### Project search permission

Start with the [temporary project](../../README.md#find-in-files). From the pilot directory, the following example lets one named command search saved files in `src/`.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch src/editor.k1
```

Enter `:ProjectSearch` and type a regular expression. Lowercase literals match either case. An uppercase literal makes the search case-sensitive. For example, `^fn` matches declarations at the beginning of a line. After 100 ms without edits, the picker shows the first hit and then the completed results. Each matching line counts once. Arrow keys change the one-line preview. Escape or Ctrl-C cancels the search.

**What you share.** A trusted startup Lua script receives the search text, matching file paths, line contents and match locations. Set `--root` explicitly. The grant covers the named command under that root. It does not grant ordinary listing, navigation, editing or saving. Unrelated plugin grants still apply independently.

**Limits.** Search reads saved, regular UTF-8 files up to 512 KiB. By default it skips hidden and ignored entries. Links, binary files, the loaded configuration and private plugin state stay out of results. Queries are limited to 4,096 UTF-8 bytes. The picker can show up to 500 matching lines, 256 spans per line and a 2 MiB result payload. A large file can be absent from the count. Opening a result and recording its query require the separate [navigation permission](#open-a-project-search-result). Use a separate permission for Alt-R. [Panel export](#export-project-search-results) has its own grant. Use [Alt-H](#search-hidden-project-files) to include hidden entries with a separate grant. See [the report](../../reports/phase-9.5-g-18/README.md#limits-and-rollback).

### Export project search results

Give the same startup command permission to search and export.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-panel project_search/ProjectSearch src/editor.k1
```

Run `:ProjectSearch` and type a query. Wait for the final count. Press Ctrl-Q to copy the ordered results into **Project Search Results** on the right. Pressing it during a pending search leaves any prior snapshot intact. An empty picker, a miss or a settled error exports an empty panel. The picker remains open. A later export replaces the list and selects its first row.

| Key | Action |
| --- | --- |
| Escape or Ctrl-C in the picker | Dismiss the picker and reveal the focused panel. |
| j, k, Down, Up | Move one row. |
| Wheel up or down over the panel | Scroll the list without changing focus. |
| g, G | Move to the first or last row. |
| PageDown, PageUp, Ctrl-F, Ctrl-B | Scroll by a page with two rows of overlap. |
| Escape in the panel | Return to editing. A narrow window can hide the panel until you refocus it. |
| Ctrl-W w from Normal mode | Focus the panel again. |
| q in the panel | Close the panel. |

Rows show an absolute path, one-based line and UTF-8 byte column, then matching text. Each row fits in 64 display cells. Edits leave the snapshot unchanged. Opening files needs the [additional panel opening grant](#open-an-exported-match). The panel disappears on plugin reload or restart. The grant adds no file access, search visibility or storage writes. Try the [disposable demo](../../README.md#keep-find-in-files-results-beside-the-editor).

### Scroll an exported list

Move the pointer over **Project Search Results** and scroll vertically. The title and result rows respond. The separator and the two status rows do not. The wheel keeps focus wherever it was, so you can scroll a visible list while typing in the file. If Escape hides the panel in a narrow window, use Ctrl-W w to bring it back.

- **Distance.** Set `mouse_scroll_lines` in the root of the [settings file](#settings). The default is three rows per wheel event. Zero disables the wheel step. PageUp, PageDown, Ctrl-B and Ctrl-F still page with two rows of overlap.
- **Selection.** The same result stays highlighted until it crosses the `scrolloff` margin. The margin shrinks in short windows. Scrolling against an unchanged edge leaves the selection alone.
- **Opening.** Use Enter with the panel focused or double-click a result. [Panel opening permission](#open-an-exported-match) still applies. Scrolling never opens a file or records a search.

Try the [240-match example](../../README.md#scroll-project-search-results). This setting currently applies only to exported project results.

### Click an exported match

With `--grant-project-panel`, a left click on a visible result selects it and focuses the panel. A click on the title or blank panel space keeps the current selection and ends any pending double-click. On narrow screens Escape may hide the list. Use Ctrl-W w to bring it back.

To open a result, [enable panel opening](#open-an-exported-match) and double-click the same row within 400 ms. You can click anywhere across that row. Opening uses the current pane and keeps the panel focused. A read-only panel never opens a file.

The editor asks the terminal for mouse reports while the panel is visible. This can affect native text selection. Close the panel with q to release mouse tracking unless breadcrumb clicks also need it. Use the wheel over the panel or page with the keyboard. See the [mouse demo](../../README.md#click-a-project-search-result) and [limits](../../reports/phase-9.5-g-26/README.md#limits-and-rollback).

### Open an exported match

Add `--grant-project-panel-open` for the same startup command as the search, export and picker opening grants. Existing grant combinations keep the panel read-only.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-panel project_search/ProjectSearch \
    --grant-project-open project_search/ProjectSearch \
    --grant-project-panel-open project_search/ProjectSearch src/editor.k1
```

Run `:ProjectSearch`, wait for the search to finish, then press Ctrl-Q and Escape. Press Enter or double-click a row to open its saved location in the current pane. The panel keeps focus. Move with j and k, Ctrl-J and Ctrl-K, or the arrows. Ctrl-G and g return to the first row. G goes to the last. Activation leaves both search histories untouched.

- **While opening**, Escape or Ctrl-C cancels the request. Pressing q also closes the panel. Otherwise Escape returns to editing.
- **If the search changed**, neither Enter nor a double-click opens a row when the original match ID is absent. Export the current search to replace the list.
- **If the file changed**, K1 refuses to open it. Resolve any unsaved changes to the target and run the search again. Unsaved changes to a different source document stay in its buffer.

See the [temporary demo](../../README.md#open-a-match-from-the-results-panel) and [limits](../../reports/phase-9.5-g-25/README.md#limits-and-rollback).

### Show or hide a search preview

With the original project search plugin, Alt-P and F4 switch between the selected-line preview and a larger result list. Either key works in both directions. Query text, matching mode, history and the selected match stay intact. Each new picker enables the preview again. Try the [temporary project](../../README.md#show-or-hide-a-search-preview).

PageDown and PageUp move by the visible result count. Ctrl-D and Ctrl-U also page results. With the preview hidden, Ctrl-F and Ctrl-B page forward and back. With the preview enabled they leave the selection alone. In a ten-row terminal narrower than 100 columns there is no room for preview text. Making the terminal taller brings it back if the preview is enabled.

The existing `--grant-project-search` permission covers the preview. Hiding it does not reduce the data shared with the plugin. Opening a match, splitting a pane and changing the matching mode still require separate grants. See [limits and rollback](../../reports/phase-9.5-g-23/README.md#limits-and-rollback).

### Switch both project search filters

Use **Ctrl-E** with a trusted startup command that has both visibility grants. No extra permission is needed. The plugin receives matching paths and entire lines, which can include credentials or private configuration in dotfiles and ignored directories. Try the [disposable demo](../../README.md#switch-both-project-search-filters) first.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-hidden project_search/ProjectSearch \
    --grant-project-ignored project_search/ProjectSearch src/editor.k1
```

| Before Ctrl-E | After Ctrl-E |
| --- | --- |
| Neither or ignored only | Both enabled |
| Hidden only or both | Both disabled |

The hidden flag determines the direction. A confirmed action changes both flags at once, keeps the query, preview and regex mode, and refreshes nonempty searches immediately. Alt-H and Alt-I remain independent. A missing permission disables Ctrl-E and masks the corresponding saved value. With `--plugin-state PATH`, a confirmed choice persists after Escape. Keep a separate state file per project.

Opening results, exporting panels and changing regex mode still have separate grants. Links, Git metadata, loaded configuration and private state stay excluded. See [verification and rollback](../../reports/phase-9.5-g-30/README.md#limits-and-rollback).

### Search ignored project files

Alt-I lets a trusted startup plugin search files excluded by supported ignore rules. Ignored files may include credentials, local exports or generated code. The plugin can read entire matching lines and paths. Start with the [temporary demo](../../README.md#search-ignored-project-files). To allow this only in `src/`, run the following from the pilot root.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-ignored project_search/ProjectSearch src/editor.k1
```

- **Alt-I** toggles `+ignored` and refreshes the current query. Dotfiles and hidden directories also need the matching hidden grant and Alt-H. Alt-R and file opening remain separate permissions.
- **F6** restores regex and clears each visibility filter authorized for that command. It preserves the query, preview and any ungranted saved visibility choice.
- **Storage** is session-only by default. With `--plugin-state PATH`, confirmed changes persist even after dismissal. Sharing that file can restore the preference in another project with the same command and grant. Use a dedicated file per project.
- **Limits** still exclude Git metadata, links, private state and the loaded configuration. Alt-F remains unavailable. To disable ignored search, omit its grant. Before downgrading, see [rollback](../../reports/phase-9.5-g-29/README.md#limits-and-rollback).

### Search hidden project files

Grant access only to a trusted startup plugin. Dotfiles such as `.env` can contain credentials. A search can send matching paths and entire matching lines to the plugin. Use a narrow root and a dedicated state file. Try the [temporary project](../../README.md#search-hidden-project-files) first.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-hidden project_search/ProjectSearch src/editor.k1
```

- **Alt-H** includes dotfiles and files under hidden directories. Press it again to hide them. The picker refreshes the current query and shows `+hidden` when enabled.
- **F6** hides hidden files and restores regex, even on an empty query. It leaves preview visibility unchanged. Alt-R, navigation, split and panel actions each require their own grants.
- **Exclusions** still apply. Project search skips symbolic and hard links, nonregular files, `.git` and `.bare` even with different capitalization. It supports a subset of ignore patterns. In descending priority, it checks `.rgignore`, `.ignore`, `.gitignore` and `.git/info/exclude`. Within each source the last matching rule wins. [Alt-I](#search-ignored-project-files) requires a separate grant. Following links remains unavailable.
- **Preferences** stay in memory unless you pass `--plugin-state PATH`. A confirmed Alt-H, Ctrl-E or F6 saves hidden-file visibility for the exact command, even after Escape. The same state file can restore that preference in another root with the same grant. Omitting the grant masks it. Use F6 before returning to an older editor, or keep separate state files. See [rollback details](../../reports/phase-9.5-g-28/README.md#limits-and-rollback).

### Switch between regex and literal search

Try the [disposable project](../../README.md#switch-between-regex-and-literal-search). This example enables toggling and preview under `src/` without opening files from the picker.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-toggle project_search/ProjectSearch src/editor.k1
```

Press Alt-R in Find in Files. The `literal` badge means punctuation is matched as typed. For example, type `[` in regex mode, then use Alt-R to search for the bracket. Smart case still applies. The picker refreshes immediately, and normal typing and history recall retain their 100 ms delay. The same shortcut switches back to regex. The decoder accepts Escape followed by lowercase `r` and the CSI-u encoding for Alt-r.

The mode belongs to the plugin owner. It stays in memory unless you supply `--plugin-state PATH`, which saves confirmed changes even if you later dismiss the picker. A shared state file shares this mode across project roots for that owner. Query history remains scoped by root. Omitting the toggle permission keeps regex mode without erasing the saved preference. Alt-R leaves the saved hidden-file preference alone.

If saving fails, the picker closes and reports the error. Restore write access and run `:ProjectSearch` again. If another process replaced the private state, restart the editor to load the new file. See [limitations](../../reports/phase-9.5-g-22/README.md#limits-and-rollback).

### Open a project search result

Try the [temporary navigation project](../../README.md#open-a-search-result). To use a real project, add `--grant-project-open` for the same explicit startup Lua script and command as `--grant-project-search`. From the pilot root in fish, the following example restricts search to `src/`.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-open project_search/ProjectSearch src/editor.k1
```

Enter `:ProjectSearch` and type a regex. Wait for the final count, use Up or Down to highlight a row, then press Enter. The result opens in the current pane. Escape or Ctrl-C cancels. During the initial search, Enter has no effect. A changed, moved, missing or newly ignored target requires a new search. Resolve unsaved edits in the target before trying again. Edits to other buffers remain intact.

The grant shares the resolved root with the script. Each successful selection moves the trimmed query to the front of a per-root list of up to 100 entries. History stays in memory unless you explicitly configure `--plugin-state`. That option writes to private plugin storage and can record sensitive searches. Omitting the open grant keeps the previous preview-only behavior.

The grant cannot open arbitrary paths, create files or choose a new split. See the [selection limits](../../reports/phase-9.5-g-19/README.md#limits-and-rollback).

### Recall a project search

With `--grant-project-open` enabled, press Ctrl-H to recall an older Find in Files query. Press Ctrl-L to move forward, then once more after the newest entry to restore the draft. Editing a recalled query starts a new draft. Escape dismisses the picker without changing history. Try the [temporary project](../../README.md#recall-a-project-search).

Enter remembers the exact query, including spaces, after a successful open. Blank queries and immediate duplicates add no entry. The picker keeps the last 100 entries per owner and resolved root. Ctrl-S and Ctrl-V update the plugin’s separate trimmed list only. Existing saved plugin history remains intact. The keyboard list starts empty when upgrading from G.20.

Queries stay in memory by default. Use `--plugin-state PATH` to save them between sessions. This can store sensitive text. The host reserves `picker_history_by_cwd` for this list. If valid state cannot be stored, the editor keeps the current file and both lists unchanged. The total private state limit remains 512 KiB.

The terminal sends Ctrl-H as byte 8 and Backspace as byte 127. If the Backspace key also sends byte 8, the editor receives the same input as Ctrl-H. See [limits and rollback](../../reports/phase-9.5-g-21/README.md#limits-and-rollback).

### Open a project result in a split

Try the [disposable split demo](../../README.md#open-a-result-in-a-split). To enable the same keys on a project, give all three grants to the same command.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/project_search.lua \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-open project_search/ProjectSearch \
    --grant-project-split project_search/ProjectSearch src/editor.k1
```

In Vim mode, wait for the completed result count. Use Ctrl-S to open below or Ctrl-V to open on the right. Enter still opens in place. The new pane gets focus. Press Ctrl-W then `w` to visit the original position.

The editor accepts two panes. If you see `Already split`, use `:close` in the pane you want to close and repeat the search. Refused splits leave the layout, buffers and search history intact. See [limits and rollback](../../reports/phase-9.5-g-20/README.md#limits-and-rollback).

### Breadcrumb permission

Try the [temporary project](../../README.md#try-file-breadcrumbs), or run this from the pilot root.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/barbecue.lua \
    --grant-breadcrumbs barbecue src/editor.k1 src/cli/paint.k1
```

Use `:bn` and `:bp` to switch buffers. The bar uses one row above the document. It hides during a split and returns after `:close`. Unloading `barbecue` removes the bar and restores the full content height. Use a separate owner for each of the guide, progress and inlay grants.

The breadcrumb snapshot gives a trusted plugin the active path relative to `--root`, the basename for a file outside it, stable window and buffer identifiers, revision, cursor position and theme information. Ordinary file notifications retain their existing metadata. This permission gives no access to text, symbols, edits or navigation. The [current scope](../../reports/phase-9.5-g-12/README.md#limits-and-rollback) covers the file trail even if a symbol provider is attached.

To use a plain-text trail, add the following section to your [settings](#settings).

```toml
[plugin_config.barbecue]
nerd_font = false
separator = ">"
truncate_marker = "..."
```

`show_directory` and `show_file` default to true. `show_folder_icon` defaults to false. Hiding both file and directory labels leaves an empty row when no symbols are visible. Use `enabled = false` to free the row.

### Split-pane breadcrumbs

Try [the offline demo](../../README.md#try-breadcrumbs-in-split-panes) or use the original plugin from the pilot root.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/barbecue.lua \
    --grant-breadcrumbs barbecue --grant-split-breadcrumbs barbecue \
    src/editor.k1 src/app.k1
```

Open `:vsplit src/app.k1` or `:split src/app.k1`. Each pane reserves one row for its file trail. Ctrl-W then `w` changes focus. Close either pane with `:close` or remove both trails with `:plugin-unload barbecue`.

Both grants must name the same explicit Lua startup script. It receives both panes’ stable window and buffer identifiers, revisions, cursor positions and file components. Paths outside the root expose just their basename in these snapshots. Those two grants alone permit no text reads, symbol requests, clicks or edits.

### Symbols in split panes

Use the [temporary demo](../../README.md#follow-symbols-in-two-panes) first. For a project, set `server` to the absolute path of a trusted stdio language server supporting `textDocument/documentSymbol`. From the pilot root, this example uses two Rust source files.

```fish
env -u NO_COLOR ./bin/red-k1 --root native --lsp "$server" \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/barbecue.lua \
    --grant-breadcrumbs barbecue --grant-split-breadcrumbs barbecue \
    --grant-split-symbols barbecue native/unicode.rs native/search.rs
```

Enter `:split native/search.rs`. All three grants must name the same startup script. The editor rejects combining split trails with the single-pane `--grant-breadcrumb-symbols` or `--grant-breadcrumb-jumps` options.

**What you share.** In this mode the existing files you name on the command line under `--root` are the authorized set. The configured server receives their text, including unsaved edits, while they are visible. The bar plugin receives their validated outlines. Scratch buffers, paths opened later, renamed destinations and files outside the root receive file labels only. Omit `--lsp` to avoid sending text to a server. Setting `show_symbols = false` disables the plugin’s outline requests while the configured server can still provide other services.

A failed initial lookup leaves a file trail. After an edit, an unsuccessful refresh can leave the previous symbol visible until the next successful refresh. These labels cannot navigate. See the [G.16 limits](../../reports/phase-9.5-g-16/README.md#limits-and-rollback).

### Clickable split symbols

Add `--grant-split-jumps barbecue` before the filenames in the [split symbol example](#symbols-in-split-panes). All four grants must name the same startup Lua script. Use [the disposable demo](../../README.md#click-a-symbol-in-either-pane) to try it without an external language server.

A left click on either header focuses that pane. Clicking a visible symbol also moves to the start of its name in that document. The divider, document rows and status line have no mouse actions. The plugin cannot use this grant to edit, open another file or create a split. Removing the grant restores read-only trails and turns off mouse reporting in this configuration.

In Vim Insert mode, typing follows focus. Two views of one buffer share an undo transaction. On a switch to a different file, the editor commits the source edit and starts undo records where you type in the destination. Press Escape before switching if you want to end Insert. See the [navigation limits](../../reports/phase-9.5-g-17/README.md#limits-and-rollback).

### Symbol breadcrumb permission

Try the [offline demo](../../README.md#try-symbol-breadcrumbs). For a project, add `--grant-breadcrumb-symbols barbecue` and `--lsp "$server"` to the file breadcrumb command above. Set `server` to the absolute path of a trusted executable that supports `textDocument/documentSymbol` for the files you open. The editor shares document text with that server. The plugin receives a normalized outline for the active file under the root, including symbol names and ranges.

The two breadcrumb grants must name the same startup script. They grant no navigation or editing rights. Without a provider the file trail still works. Set `show_symbols = false` under `[plugin_config.barbecue]` to suppress outline requests. To customize a specific icon, use a separate table.

```toml
[plugin_config.barbecue.icons.overrides]
method = "M"
module = "P"
```

The plugin keeps the last visible trail while an update is pending. See the [scope and limits](../../reports/phase-9.5-g-13/README.md#limits-and-rollback) for stale responses and file changes.

### Breadcrumb navigation

Try the [temporary project](../../README.md#click-a-symbol-breadcrumb) first. To enable navigation in your own project, set `server` to the absolute path of a trusted language server for your files. It will receive the active document. From the pilot root, for example, use a server that understands K1.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/barbecue.lua \
    --grant-breadcrumbs barbecue --grant-breadcrumb-symbols barbecue \
    --grant-breadcrumb-jumps barbecue --lsp "$server" src/editor.k1
```

All three flags must name the same startup script. Click the name or icon of a visible symbol in the top row. The editor places the cursor at the server’s selection start. Directory names, filenames, separators and the truncation marker have no action. A bar can retain old labels while the outline refreshes. Those labels cannot authorize jumps.

The new grant enables terminal mouse reporting. This can affect how you select text in your terminal. Omit the last grant for keyboard use with a read-only trail. The grant gives the plugin no permission to open another file, switch panes or edit. See the [limits and rollback](../../reports/phase-9.5-g-14/README.md#limits-and-rollback).

### Inlay hint permission

Try [the offline demo](../../README.md#try-inlay-hints) first. To use a trusted language server supporting `textDocument/inlayHint`, set `server` to its absolute executable path and run this from the pilot root in fish.

```fish
env -u NO_COLOR ./bin/red-k1 --root native --lsp "$server" \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/inlay_hints.lua \
    --grant-inlay-hints inlay_hints native/unicode.rs native/search.rs
```

The plugin shows type labels by default. To include parameter names, put this section in your [settings](#settings).

```toml
[plugin_config.inlay_hints]
parameter_hints = true
```

After you edit or scroll, the plugin waits 120 ms before requesting new hints. The labels occupy spare space at the ends of lines. They never enter saved text or undo history. Use `:plugin-unload inlay_hints` to remove them, or omit the grant and script on the next launch.

The server receives the active document, including unsaved edits. The hint grant supplies visible line numbers, two theme colors, and a filtered list of positions, labels and kinds. It provides no permission to edit the document or execute commands from a label. Use separate owners for indentation guides, progress and hints. See [limits and differences](../../reports/phase-9.5-g-11/README.md#limits-and-rollback).

### Reference permission

The [example](../../README.md#find-references) runs offline. For a project, set `server` in fish to the absolute path of a trusted language server supporting `textDocument/references`. From the pilot root, run

```fish
env -u NO_COLOR ./bin/red-k1 --root native --lsp "$server" \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/lsp_symbols.lua \
    --grant-references lsp_symbols/LspReferences \
    native/unicode.rs native/search.rs
```

Move to an identifier and run `:LspReferences`. Red requests declarations and uses, then excludes ranges spanning the current line in this file. For a small response, one remaining result opens automatically. Larger responses load in batches of 64, up to 4,096 authorized entries within the [message limits](../../reports/phase-9.5-g-10/README.md).

Type to filter file names, folders and positions locally. Uppercase letters make the query case sensitive. Use the arrows to move, Alt-P or F4 to toggle the preview, Enter to jump, and Escape to cancel. You can cancel while waiting for indexing.

The server receives the current document, including unsaved text, and the cursor position. The plugin receives authorized file names and ranges. Only existing files explicitly opened at startup under the root qualify. The picker previews in-memory text. A path from the server cannot open a new file.

You can grant all three symbol commands to the same script. The references command tracks indexing internally. Give `--grant-progress` to a separate overlay owner such as `fidget`, since a worker waiting on its own picker cannot run a progress callback.

### Workspace symbol permission

Try [the two-file demo](../../README.md#search-symbols-across-files) first. To use your own language server, set `server` to its absolute executable path and run from the pilot root in fish.

```fish
env -u NO_COLOR ./bin/red-k1 --root native --lsp "$server" \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin reference/plugins/lsp_symbols.lua \
    --grant-workspace-symbols lsp_symbols/LspWorkspaceSymbols \
    native/unicode.rs native/search.rs
```

After the script loads, run `:LspWorkspaceSymbols`. The server must support `workspace/symbol`. Typing filters the current rows immediately and sends another search after 100 ms without an edit. A spinner indicates pending work. The status count covers the eligible results before local filtering. Use arrows or Ctrl-J/K to move, Page Down or Ctrl-D and Page Up or Ctrl-U to move by page, Enter to choose, and Escape to cancel.

Use a trusted script and server. The server receives search text and the active document, including unsaved edits. The granted command sees queries and symbol metadata. Only explicitly opened, existing startup files under the root are eligible. Opening another path with `:e` does not expand the set. The editor never opens a server-supplied path to preview or select a result. A changed path, retired owner or stale result cannot authorize navigation.

This grant is separate from document symbols, references, broad workspace access and editing. To add document symbols, also pass `--grant-symbols lsp_symbols/LspDocumentSymbols`. Results retain up to 4,096 authorized entries, subject to the [size limits](../../reports/phase-9.5-g-9/README.md). Locations that need a separate resolve request remain open.

### Document symbol permission

Start with the [disposable example](../../README.md#navigate-to-a-document-symbol). To use your own Rust language server instead, set `server` to the absolute path of its executable. Run from the pilot root in fish with the pinned reference and both binaries available.

```fish
env -u NO_COLOR ./bin/red-k1 --lsp "$server" --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin reference/plugins/lsp_symbols.lua \
    --grant-symbols lsp_symbols/LspDocumentSymbols native/unicode.rs
```

Choose a trusted server and script. The server receives the document, including unsaved changes. The granted command receives symbol names, details, ranges, file identity and revision. It can preview the matching rows and navigate to the selection. General document access, edits, progress events, arbitrary locations, other commands and agents need separate authority.

Run `:LspDocumentSymbols`. Type to filter, use Up or Down and press Enter to move in the current pane. Escape cancels a pending request or dismisses the picker. The location column in the list counts UTF-16 code units. The editor cursor counts graphemes, so those numbers can differ after emoji and combining marks.

The server must advertise document symbols. Up to 64 entries appear together. Larger outlines open with a loading count and gain up to 64 rows at a time. You can type, use Page Up or Page Down, select an existing match or cancel while the list grows. A new batch preserves the current selection. Try the [1,024-function example](../../examples/outline/preview.py).

The picker retains the first 4,096 entries including children. A larger result shows a truncation notice. A response can still exceed the byte or nesting limits before reaching that count. The [batch report](../../reports/phase-9.5-g-8/README.md) lists those limits. Symbols from another file and invalid coordinates still return an error.

With the symbol grant enabled, these settings in `config.toml` customize the two-cell icon column. Lowercase keys name symbol kinds. Omit a key to keep the default glyph, use an empty string to hide it, or set `enabled = false` to hide all icons.

```toml
[plugin_config.lsp_symbols.icons]
enabled = true

[plugin_config.lsp_symbols.icons.overrides]
function = "fn"
field = ""
```

### Progress permission

Use [the local demo](../../README.md#watch-language-server-progress) to try the original `fidget.lua` plugin. For a configured language server, set `server` to the absolute path of the trusted executable. From the pilot root in fish, run

```fish
env -u NO_COLOR ./bin/red-k1 --lsp "$server" --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin reference/plugins/fidget.lua --grant-progress fidget native/unicode.rs
```

The server must send work-done progress. The grant exposes progress tokens and values, including any filenames or messages the server supplies. It also provides terminal size and two theme styles during activation. The host omits the workspace root from the progress metadata. The grant provides no document editing, viewport or agent permissions.

Select exactly one `--plugin OWNER.lua` at startup. A separate plugin can hold the viewport grant. A successful `:plugin-reload fidget` replaces the overlay and cancels the old timers. A failed reload keeps the current owner. Use `:plugin-unload fidget` to clear an unfinished task if a server disconnects without sending an end. A later `:plugin-load` does not recover the grant.

The overlay sits above the status line. It shows at most 60 cells per line and truncates from the left. This batch uses one server and the language of its first document as the client label. `:cancel` still targets search and formatting. It does not request cancellation of background progress.

### Viewport permission

Run from the pilot root with the pinned Red checkout and both binaries built.

```fish
env -u NO_COLOR ./bin/red-k1 --root src --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin reference/plugins/indent_guides.lua --grant-viewport indent_guides \
    src/editor.k1 src/app.k1
```

Use `j`, `k`, `G` and `gg` to move. Try `:bn` and `:bp` to switch files. To remove the guides use `:plugin-unload indent_guides`.

Choose a trusted plugin. This grant includes unsaved text, even the portions of a visible logical line beyond the screen edge. The startup script and its listeners can retain what they read. The viewport omits the source path. Existing file events can still carry paths. No document editing, agent or workspace command rights come with this flag.

Exactly one explicit `--plugin OWNER.lua` must match. A successful reload of that path keeps the grant. A failed reload leaves the current owner in place. Discovery and `:plugin-load` cannot acquire it. Drawing is limited to spaces and `│` on whitespace in the focused pane, across up to 32 namespaces, 512 entries and 64 KiB of UTF-8 decoration text.

### Search event permissions

Lua listeners can subscribe to `search:highlighted` and `search:cleared`. A highlight includes the stored direction and source action. By default neither event includes the term. The optional search grant applies to one exact owner across reloads. It does not confer document or file access. The bundled plugin works without this grant.

An ordinary command or event listener can call `ctx.editor.clear_search_highlight()`. The host checks that the callback still refers to the current search. Read-only agent tools cannot issue this call.

## Session restore

Start with the [two-file example](../../README.md#try-session-restore). Its [fixture](../../examples/session/preview.py) shows how the private K1 storage file encodes a Red snapshot. When using your own snapshot, select the trusted worker and plugin explicitly from the saved directory.

```fish
env -u NO_COLOR /path/to/red-k1 --plugin-host /path/to/red-k1-plugins \
    --plugin /path/to/session_restore.lua --plugin-state session.json \
    --grant-restore session_restore
```

- The state file must be private to your account. The editor looks up the owner's `latest:<physical-directory>` entry first. It falls back to the original `latest` key only if no scoped entry exists. A single state file can hold several directories. The editor never imports the original Red preferences file directly.
- Startup file arguments take priority. Typing or pasting before the restore finishes preserves the scratch buffer and cancels the pending restore. A reload, runtime load, discovered plugin, ordinary command or agent call cannot claim startup authority.
- The working directory, workspace root and snapshot directory must agree. A snapshot can list up to 16 files. The editor considers only clean, existing UTF-8 text files directly inside the directory, up to 512 KiB each. It skips links, special files, ignored, hidden and sensitive names under the pilot rules, binary data, settings and plugin storage. Check `:plugin-log` for warnings.
- Versions 1 and 2 with one editor pane are supported. Changing the window's saved wrap flag does not rewrite settings. General panel layouts, split restoration and crash recovery remain open.

### Save one exported search result

Start in the project directory with a private state file and two trusted startup plugins. These fish commands use separate grants for writing and reading. Saving a result never grants navigation.

```fish
set pilot /path/to/red-k1-pilot
set search project_search/ProjectSearch
set common --plugin-host $pilot/bin/red-k1-plugins --plugin-state .red-session.json \
    --plugin $pilot/reference/plugins/session_restore.lua
set project --plugin $pilot/reference/plugins/project_search.lua \
    --grant-project-search $search --grant-project-panel $search

env -u NO_COLOR $pilot/bin/red-k1 $common $project \
    --grant-session-save session_restore --grant-project-panel-save $search ink.txt
```

Run `:ProjectSearch` and find one matching line in the clean active file. Press Ctrl-Q to export, Escape to dismiss the picker, then Escape to return focus to the document. Leave the panel visible and quit with `:qa`. Use one of these commands to reopen.

```fish
env -u NO_COLOR $pilot/bin/red-k1 $common $project \
    --grant-restore session_restore --grant-project-panel-restore $search
env -u NO_COLOR $pilot/bin/red-k1 $common --grant-restore session_restore
```

- **With both restore permissions**, a valid result appears beside the editor. **Session only** reopens the file without sending the result to the plugin.
- Only one ordinary result from a clean, direct child of the current directory is eligible. Hidden or ignored searches, changed files, long or unsafe lines and multi-row exports do not qualify. A new query alone keeps the exported row. Export again to replace it.
- The host records a root-scoped command, leaf name, line, UTF-8 byte column, file stamp and snapshot timestamp. It saves no query, label, preview or line text for the panel. The regular v2 snapshot keeps its empty panel list.
- Close the panel with `q` before a session save, or save the session without the panel-save grant, to clear that directory's companion record. Read-only launches leave state intact. See the [demo](../../README.md#save-an-exported-search-result) and [rollback](../../reports/phase-9.5-g-32/README.md#limits-and-rollback).

### Restore one search result

The [temporary demo](../../README.md#try-a-restored-search-panel) supplies a version 2 session with one window and a visible Project Search intent. The session owner and the project owner must be separate, explicitly loaded startup Lua plugins. Use the following flags only with trusted scripts. The project plugin receives a matching line of current file text.

```fish
set pilot /path/to/red-k1-pilot
env -u NO_COLOR $pilot/bin/red-k1 --plugin-host $pilot/bin/red-k1-plugins \
    --plugin $pilot/reference/plugins/session_restore.lua \
    --plugin $pilot/reference/plugins/project_search.lua \
    --plugin-state .red-session.json --grant-restore session_restore \
    --grant-project-search project_search/ProjectSearch \
    --grant-project-panel project_search/ProjectSearch \
    --grant-project-panel-restore project_search/ProjectSearch
```

- Run in the saved directory without file arguments. The [seed format](../../phase95g31/contract.md#seed-and-authorization) places the intent in the session snapshot and the row under the project owner's `exported_panel:<physical directory>` key. That key is private to the host.
- Only the active restored file is eligible. The full saved line must match current disk and editor bytes. A stale or invalid row leaves the document open without a panel. Keyboard input during startup cancels pending restoration.
- The panel starts unfocused. Enter and double-click cannot open the restored row, even with ordinary navigation grants. This older seed requires the panel-restore grant because it puts the intent inside the session snapshot. The [export workflow](#save-one-exported-search-result) keeps that snapshot compatible with session-only restore.

## Save a session on exit

To use both permissions, launch from the directory you want to remember. Set `pilot` to the path of this checkout and choose a private state file. The example uses only explicitly supplied files on the first launch.

```fish
set pilot /path/to/red-k1-pilot
set session_args --plugin-host "$pilot/bin/red-k1-plugins" \
    --plugin "$pilot/reference/plugins/session_restore.lua" \
    --plugin-state .red-session.json \
    --grant-session-save session_restore --grant-restore session_restore
env -u NO_COLOR "$pilot/bin/red-k1" $session_args notes.txt todo.txt
env -u NO_COLOR "$pilot/bin/red-k1" $session_args
```

- **Saving** records names, cursor and viewport positions, active buffer and wrapping after an accepted quit. The Lua hook can see paths and dirty flags for eligible files. It receives no document text. Only trusted explicit startup code should have this permission. A reload or unload invalidates the grant for the remainder of the process.
- **Restoring** requires `--grant-restore` separately. Specifying any file takes priority. A canceled restore that leaves the initial scratch unused preserves an existing nonempty session when both grants name the same owner.
- **Dirty files** are excluded on `:qa!`. Use `:w` or `:wq` to save document changes you want to keep. A normal quit with dirty buffers stays in the editor.
- **Storage** uses private permissions and a 512 KiB total size limit. Keys beginning with `latest:/` belong to the host. The supported layout has one pane and up to 16 open buffers. The same file eligibility rules as startup apply. Close other panes before quitting.
- **Failure** returns a nonzero status after restoring the terminal. A failed hook, stale reply, conflicting file update or interrupted capture leaves the previous session intact. A completed document write survives a later session failure. See [the report](../../reports/phase-9.5-g-4/README.md) for timing and scope.

## Read-only Git status

**G.34 is fixture-only.** The launcher requires a private root under `/private/tmp` and rejects the `.git/config` created by `git init`. A normal repository will fail this check. Use the [disposable demo](../../README.md#git-status-demo-fixture-only). Its setup writes test files and local commits before launching the editor. Leave your own repositories and configuration intact.

- **Access.** Only the explicit startup Lua owner can use the grant. The script receives the branch, paths, object IDs and status flags in Git's porcelain v2 format. Other commands, process grants, providers and background callbacks stay disabled for that owner.
- **Isolation.** Use only a private, single-user disposable repository under `/private/tmp`. Both the root and its ordinary `.git` directory are pinned at startup. Repository configuration, redirected metadata, alternate objects and linked worktrees are unsupported. Keep the fixture under your control throughout the session. The checks do not sandbox concurrent changes by another program running as you.
- **Operation.** The host launches `/usr/bin/git` directly with fixed arguments and an isolated environment. No staging, writing, hooks, filters, network access, credentials, secondary diffs, polling or automatic refresh. Press `q` or Escape and run `:GitDashboard` again to reload.
- **Limits.** The list contains up to 500 changes. The job rejects failed scans, output beyond 256 KiB, unsafe labels and invalid UTF-8. The metadata check accepts up to 4,096 entries across 16 directory levels. A failed command can retire the plugin. Restart the demo to reset it.

## Read-only edit history

Try the [disposable demo](../../README.md#inspect-edit-history) first. From the pilot root you can also open a file with the shipped Lua plugin and its adjacent modules.

```fish
env -u NO_COLOR ./bin/red-k1 --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin reference/plugins/agent.lua --grant-history agent/AgentHistory src/editor.k1
```

**What you share.** Running `:AgentHistory` gives the script access to the edit history of all named open buffers, including unsaved, deleted and undone text. Paths beneath the root are relative. External files use the buffer number and filename. Choose a trusted worker and plugin. Use a separate owner for any other grants. Reloading this owner requires a restart.

**Controls.** Move with `j`/`k` or the arrow keys. Press `a` to switch between all edits and agent edits. Close with `q` or Escape. The editor keeps focus inside the view from command submission through close. The host consumes `r` without invoking a callback. This grant enables no provider, conversation, revert or automatic write.

**Limits.** The list shows the newest 500 entries at most. The host stops adding entries when the encoded response reaches 256 KiB. Previews use replacement lines recorded at edit time, capped at 400 lines and 1,000 Unicode scalars per line, with a 64 KiB preview budget. The view clips detail to the space available. A terminal at least 88 columns wide shows details beside the list. One invocation allows up to 2,048 views, including the initial display and each selection or filter update.

## Local agent permissions

Use [the disposable demo](../../README.md#try-a-local-agent) first. The provider is a **trusted executable**. It runs in its own process group with a minimal environment and working directory `/`. It runs without an OS sandbox. A program you launch can independently access resources with your OS privileges. The included script uses no network, model or account.

| Flag | What it permits |
| --- | --- |
| `--agent-provider /absolute/path` | Start one local provider on the first prompt. The editor sends prompt text and session identifiers, with no automatic transcript or file context. |
| `--agent-read doc.md` | Ask to share an explicitly selected page of the active file, including unsaved text. |
| `--agent-write doc.md` | Ask to edit and save that same file after a successful read in this turn. Requires a matching read grant. |
| `--grant-agent OWNER/COMMAND` | Allow an ordinary Lua command to start or control its owner's session. Requires the plugin worker. A plugin cannot authorize file tools on your behalf. |

Select an existing regular file directly under the resolved root. Open it first. Its name can have up to 31 ASCII letters, digits, dots, underscores or hyphens. Hidden names, links, sensitive names, ignored entries and private state files are restricted. The editor refuses automated writes to `red.toml`. Use only disposable roots with trusted path and ignore configuration.

| Command | Behavior |
| --- | --- |
| `:ask TEXT` or `:ask` | Send text or open the composer. Wait for completion before submitting another turn. |
| `:agent-last` | Redisplay the last response in the status line. Long answers are clipped to fit. |
| `:agent-stop` | Stop the active turn and close the provider. Escape in Normal mode also stops a pending turn outside a decision. |
| `:agent-reset` | Close the session and clear the answer before starting a fresh one. |
| `:agent-revoke` | Disable the provider and its grants until the editor exits. |

**Review each request.** The dialog starts on Cancel. Press lowercase `y` to approve. Enter, Escape and `n` decline. Use arrows to review long changes before saving. A declined tool cannot prompt again in the same turn. Editing, reloading or leaving a document invalidates its prior read. Unsaved changes can be read with approval, but prevent an agent write.

The file tools accept one-based pages of at most 1,000 lines and 256 KiB. A batch can contain up to 128 edits in zero-based UTF-16 coordinates. A turn permits 32 calls and 64 KiB of reply text, with a 30-second execution budget excluding user decisions. If a save fails after approval, check the dirty indicator and use undo to restore the prior buffer. See [the local wire format](../../phase95f/abi.md) and [the limits of the trial](../../reports/phase-9.5-f/README.md).

## Local plugin services

Start with [the disposable examples](../../README.md#try-local-plugin-services). These flags require `--plugin-host`. Only load trusted tools. The editor does not provide an OS sandbox.

| Flag | Scope |
| --- | --- |
| `--grant-files OWNER/COMMAND` | Allow this command to list directories and search saved text beneath the resolved `--root`. Specify the root explicitly to limit access. |
| `--grant-process OWNER/TOOL=/absolute/path` | Let this owner's Lua commands launch that executable through the named alias. By default the allowed argument vector is empty. |
| `--process-arg ARG` | Repeat immediately after the process grant for each argument in order. The entire vector must match, including spaces and empty arguments. |

**Timers.** Ordinary commands and listeners can call `ctx.time.now()`, `set_timeout`, `cancel_timeout` and `debounce`. A plugin can hold 256 timers. The editor delivers a due timer to its owner after the current callback. It cancels outstanding timers on unload and successful reload.

**Tools.** The host passes the granted arguments directly to the executable with the workspace root as its working directory, closed input via the null device and a minimal PATH and locale. Choose the executable carefully. A permitted tool can access files or other services with your OS privileges. The Lua API accepts `command` and `args`. It rejects guest-supplied environment, input, working directory and raw-output options.

The [stream example](../../examples/services/version.lua) listens for stdout, stderr, error and exit. Each stream preserves its own line order. The host caps each line at 256 KiB and total raw output at 2 MiB across both streams. It allows 16,384 line events per job, 16 jobs per owner, 32 overall and 30 seconds per job. Stopping a handle, retiring its owner or quitting stops the process group. A failed reload leaves the original owner and jobs intact.

**File queries.** A file grant can expose saved text anywhere within the selected root. It is independent of open-buffer and document permissions. The [workspace example](../../examples/services/workspace.lua) searches literal text and can display the resulting matches in a picker. Searches skip hidden paths, ignored entries under the pilot's root rules, links, binary data, non-UTF-8 files and files larger than 512 KiB. Directory listings skip special files and links. Neither API writes files or opens matches. Direct paths must be relative and cannot traverse a parent directory.

Directory results stop at 4,096 entries. Content results stop at 500 rows. Both use a 2 MiB encoded item budget. Check the `truncated` flag. Long-running queries remain subject to the command deadline. Regex, live updates, filesystem writes, watcher APIs and general subprocess execution remain outside this trial.

## Read-only directory panels

Try [NeoTree](../../README.md#inspect-a-directory-with-neotree) with the supplied command. The existing `--root` policy applies to ordinary directories. A root defaults to the startup directory when omitted. Choose trusted code and scope the grant carefully. **An ordinary file grant can expose saved text.**

- **Scope.** One matching `--grant-files OWNER/COMMAND` on a direct startup Lua script with a compatible panel listener narrows that command to a root listing and one read-only panel. The guest receives names, relative paths and kinds. The host chooses the initial selection locally. Other commands, file reads, writes, persistence, timers, providers and processes stay disabled for this reader.
- **Listing.** Directories precede files. All `ListDirectory` clients now use Red's Unicode lowercase ordering. The panel omits hidden, ignored and unsafe entries, links, special files and private configuration and state. It marks a limited snapshot when the listing is truncated.
- **Interaction.** Move with `j` or `k` and the up or down arrow. Press `q` or Escape to close and return to the editor. The panel clips the right of the visible document while focused. Reopening reads current names. The tree cannot open files, expand folders, watch for changes or decorate entries with Git status.

## Plugin dialogs

Try [the dialog examples](../../README.md#try-plugin-dialogs). Only ordinary Lua commands may open a dialog. A dialog does not grant access to the document. The editor keeps one dialog in focus and suspends the command's remaining timeout while you decide.

| Surface | Keys and behavior |
| --- | --- |
| Picker | Type a filter. Uppercase ASCII makes it case-sensitive. Use Up and Down or Ctrl-P and Ctrl-N to move. Enter chooses the highlighted item. With no matches, Enter leaves the picker open. Escape cancels. |
| Input | Typing replaces the selected initial value. Left and Right move the caret. Enter submits trimmed text. Blank input cancels. |
| Confirmation | Cancel starts selected. Use Left or Right and Enter, or press Y or N directly. An ellipsis indicates clipped text. |
| Composer | Enter submits a nonblank draft. Tab inserts a tab. Ctrl-P and Ctrl-N recall history and restore the draft. Escape enters Normal mode, then Escape cancels. Use `i` or `a` to resume typing. |

Ctrl-C cancels the current dialog. Ctrl-Q checks for unsaved changes except in a project picker with [export permission](#export-project-search-results). Pasting into a picker or input takes the first line. A composer accepts multiline paste. Keep prompts under 128 KiB. Pickers accept up to 4,096 rows. Labels and row IDs can use up to 4,096 bytes each. The existing 512 KiB incoming frame limit also applies.

[Try the bundled pickers](../../README.md#try-reds-bundled-pickers) with explicit plugin paths. In BufferPicker, arrow keys move the preview, F4 or Alt-P toggles it, Ctrl-S opens a horizontal split and Ctrl-V opens a vertical split. Splits require Vim mode and a free pane. After switching files, the previous buffer is selected by default. The preview shows one line from the live document. The theme browser exposes the two built-in themes. It never writes a setting.

[The picker protocol](../../migration/phase95/PARITY.md#batch-g1-bundled-pickers) supports one modal per command. While an action runs, K1 holds up to 256 input events and 128 KiB of paste. Overflow discards the burst. Each update counts toward the 32-request limit. A failing command can be invoked again. Arbitrary disk previews, persistent theme changes, other action keys, mouse selection and exact fuzzy ranking on ambiguous paths remain open.

## Local packages

Use a trusted directory. Discovery reads local manifests and prepares their entries at startup. A discovered Lua package with activation commands or events delays its activation hook until a matching trigger. Direct loads and explicit reloads activate immediately. An event can trigger activation even when the script has no listener. A manifest alone grants no editor permissions.

- **Manifest.** Use [the sample](../../examples/packages/visits/red-plugin.toml) with a lowercase ID of up to 64 ASCII letters, digits, underscores or hyphens. Lua packages target Red 0.23.0. A single Husk script can also serve as an entry. The worker checks the version range and declared commands.
- **Modules.** Import during initialization. For example, `require("lib.message")` reads `lib/message.lua` under the package root. A loose `foo.lua` uses `foo/`. A loose `init.lua` uses its parent. The loader rejects symlinks within packages, cycles and missing return values. Imports are cached per generation. Reload to pick up disk changes.
- **Limits.** A manifest can use 64 KiB. Entry and module sources share 8 MiB, with up to 256 modules, 32 nested imports and a three-second load deadline. Exported reload state is limited to 64 KiB.
- **Settings.** Lua commands can read `theme`, `relative_line_numbers`, `scrolloff`, `startup_file_count` and `startup_session_resumed`. The ready callback also gets owner-local storage reads. Only the authorized startup owner receives `cwd` during readiness. Use `red.configure` for initial values. A blocking read during activation fails. A callback can run after the hook returns.
- **Storage.** Ordinary Lua commands can use `ctx.storage.get` and `ctx.storage.set` under their owner ID. Treat that ID as a trust boundary when reusing a state file. The 512 KiB total includes all owners. K1 creates a private JSON file on the first successful write. Use an existing directory and a separate path from config and editor files. Conflicting disk edits, links or malformed state prevent writes. Keep secrets out of this file.

Try [the counter](../../README.md#try-a-local-package) to see which data survives a reload or a restart.

### Document permissions

Use the [scratch example](../../README.md#try-a-document-edit) first. A document grant lets an ordinary Lua command read the active file's unsaved text and path, apply revision-checked edits and undo its own latest transaction. The grant names the file stem and command, so only reload scripts you trust. Agent grants are separate and remain read-only. This batch does not grant document access to agent calls or event listeners.

- `ctx.documents.snapshot()` returns the active buffer index, path, revision and text. An explicit path must identify the active file.
- `ctx.documents.apply(options)` checks the revision and all ranges and optional expected text before editing. Ranges are half-open and use zero-based lines and Unicode scalar indices. A successful batch is one undo step. Use `:w` to save.
- `ctx.documents.undo(options)` requires the transaction ID returned by apply. An intervening user edit or a plugin reload prevents that plugin from undoing the old transaction. Ordinary editor undo remains available.

Each command may issue up to 32 requests within three seconds. Each apply has a limit of 256 edits. Each intermediate document and each incoming worker frame must fit within 512 KiB. Escaping text for JSON adds to the frame size. Up to 64 document grants are supported.

### Workspace permissions

The [workspace example](../../README.md#inspect-open-buffers) uses one grant per command. A workspace grant allows a Lua command to read and edit every open buffer, switch files, move the cursor and inspect editor state. It applies to the owner and command names, including after reload. Only load scripts you trust. Neither this grant nor a document grant enables these methods during an agent call. Existing document-only grants stay confined to the active file.

- `ctx.buffers.list()` returns buffers in recent-use order. `ctx.buffers.open(id)` selects by stable, one-based ID. Use the separate zero-based index for document and window fields.
- `ctx.editor.open_location(location, direction)` opens an existing buffer in a horizontal or vertical split. Use its exact path, zero-based line and UTF-8 byte column with `column_encoding = "utf8-byte"`. Both preview and split reject unopened paths.

- `ctx.documents.snapshot(path)` reads the current contents even when the file is hidden. A targeted apply or undo selects the open file. Missing paths do not open files. Saving still requires an explicit write.
- `ctx.buffers.text(start_line, end_line)` reads active text with an exclusive end line. `ctx.editor.cursor()` uses grapheme positions. `ctx.editor.display_column()` counts cells. Use the [coordinate functions](../plugins/queries.k1) for Unicode scalar conversion.
- `ctx.snapshot.info()`, `ctx.snapshot.windows()` and `ctx.snapshot.viewport()` describe the start of the command. The corresponding `ctx.editor` methods query the live editor. `ctx.editor.selection()` supports Helix selection state.
- `ctx.documents.history()` exposes buffer history in node order. The `"workspace"` scope returns up to 500 recent entries across named files. User labels are approximate. Plugin labels and transaction ownership come from the actual history node.

The [supported fields](../../phase95b/abi.md) cover a subset of the Red API. The worker accepts callback-style requests inside ordinary commands. They share the command's time and request budget. Event listeners receive metadata without a copy of the document text.

## Where the work happens

- [Input](input.k1) decodes the terminal byte stream. [Commands](commands.k1) handles command-line editing, save requests and view shortcuts.
- [The workspace](workspace.k1) retains one editor and history per document. It routes the active pane and keeps edits in hidden buffers. Both shared panes still use one document.
- [The painter](paint.k1) emits ANSI for changed rows. It copies the previous frame into its own arena before the editor can invalidate borrowed glyphs.
- [Language tools](tools.k1) coordinate [workspace matches](../language/search.k1), [syntax colors](../language/syntax.k1), [versioned notifications](../language/server.k1) and [UTF-16 edits](../language/edits.k1).
- [File operations](files.k1) compare against the saved baseline, then mark a successful write in the history session. The [host interface](../../phase7/abi.md) handles OS calls.

Use local UTF-8 regular files up to 512 KiB. Saves stage bytes alongside the destination, check for conflicts and replace the name atomically. This changes the inode, requires a writable directory and excludes multiply linked files and symbolic link destinations. A force command still respects those limits. Conflict checks happen at save time. Keep backups when trying the pilot on important files.
