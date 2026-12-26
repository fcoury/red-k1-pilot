# Red K1 migration pilot

**[Current roadmap](ROADMAP.md)** · [Phase 9.5 plan](migration/phase95/PLAN.md) · [API coverage](migration/phase95/coverage.tsv) · [Original migration strategy](MIGRATION.md)

## Run Red K1

This is a native K1 terminal editor for Apple Silicon macOS. The [build](scripts/build.sh) uses K1 v2026.12.02, Apple Clang and Cargo for the pinned Unicode and regex libraries. It builds a local binary without installing anything. Python and the Rust Red checkout are unnecessary for interactive use.

```fish
env -u NO_COLOR ./scripts/build.sh
./bin/red-k1
./bin/red-k1 --root src src/editor.k1 src/app.k1
```

**This version writes real files.** Start with a scratch buffer or a disposable copy. Press `i` to type, Escape to return to Normal mode, `:w` to save and `:q` to quit. Ctrl-Q checks for unsaved buffers. `:q!` discards edits in all buffers. Use `:bn` and `:bp` to switch files, `:vsplit` to split, Ctrl-W then `w` to switch focus, and `:close` to close one pane.

**Try a workspace search.** With the last command above, type `:grep editor` and press Enter. Use `:cn` and `:cp` to move between matching lines. Search reads saved files under `src/`. K1, Rust and JSON files get syntax colors automatically.

Use `--formatter` or `--lsp` with an absolute executable path to enable `:format`. With a language server, `:diagnostics` shows messages for the active document. Press Escape or enter `:cancel` to stop a search or formatting request. See the [native guide](src/cli/README.md) for settings, the 512 KiB per-file limit and save restrictions.

## Try a plugin

The editor starts with plugins off. The optional [VM worker](native/plugins/) uses Lua 5.5 and the Husk runtime from the pinned Rust checkout. To try the [two examples](examples/plugins/) on this Mac, run the following in fish from the repository root.

```fish
env -u NO_COLOR ./scripts/build-plugins.sh
env -u NO_COLOR ./bin/red-k1 --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin examples/plugins/buffers.lua --plugin examples/plugins/greeting.hk \
    --grant buffers/CountBuffers src/editor.k1 src/app.k1
```

Try `:plugins`, `:Buffers`, `:HelloHusk` and `:agent buffers/CountBuffers dirty=true`. The last command runs a local read-only tool against the editor's current buffer list. See [plugin commands and limits](src/cli/README.md#plugins).

## Inspect a directory with NeoTree

With the editor and plugin worker built, run this from the pilot root.

```fish
env -u NO_COLOR ./bin/red-k1 --root src \
    --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin reference/plugins/neotree.lua \
    --grant-files neotree/NeoTree src/editor.k1
```

1. **Open the tree.** Enter `:NeoTree`. The left panel lists the immediate children of `src` and selects `editor.k1`.
2. **Move.** Use `j`, `k` or the arrow keys. The document stays in place.
3. **Return.** Press `q` or Escape. Reopen the command for a fresh listing. Use `:qa!` to exit.

Choose an ordinary directory with `--root`. The current view is a read-only snapshot. Folder expansion, file opening, watches and Git decorations remain unavailable. Read [what the file grant allows](src/cli/README.md#read-only-directory-panels) before using another script.

## Git status demo (fixture only)

**G.34 is fixture-only. Ordinary Git repositories are unsupported.** The frozen launcher requires a private root under `/private/tmp` and rejects `.git/config`, which even `git init` creates. Leave your own repository and configuration intact.

With the editor and plugin worker built, run the [demo](phase95g34/controls.py) from the pilot root. It creates its own private repository and opens a separate test file.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g34" python3 -B phase95g34/controls.py --demo
```

1. **Open status.** Enter `:GitDashboard`. The staged and unstaged sections both include `stage.txt`. The untracked section includes `notes.txt`.
2. **Move the selection.** Use `j`, `k` or the arrow keys. The selection skips section headers.
3. **Close or refresh.** Press `q` or Escape. Reopen the command for fresh status. Exit the demo with `:qa!`.

Only status is available. See [the grant and repository restrictions](src/cli/README.md#read-only-git-status).

## Inspect edit history

Try the shipped Agent plugin's `:AgentHistory` command with both binaries built. This demo creates a disposable file and grants access only to history. It runs locally without starting an agent.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g33" python3 -B phase95g33/controls.py --demo
```

1. **Make two edits.** Type `iabc`, press Escape, type `jAxyz`, then press Escape.
2. **Inspect the changes.** Enter `:AgentHistory`. The newest edit shows `+ xyz`. Press `j` for `+ abc` and `k` to return.
3. **Filter by author.** Press `a` for agent edits only. This file has none. Press `a` again to restore the list.
4. **Return to the file.** Press `q` or Escape. Use `:qa!` to discard the demo edits and exit.

See [read-only history permissions and limits](src/cli/README.md#read-only-edit-history) before granting access to your own buffers.

## Save an exported search result

Try a real export, exit and restart in a disposable directory. These commands use both binaries in `bin/`.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g32" python3 -B phase95g32/controls.py --demo
env -u NO_COLOR PYTHONPATH="$PWD/phase95g32" python3 -B phase95g32/controls.py --demo --session-only
```

The first launch exports the `amber` match with Ctrl-Q, changes the query to `cyan37`, then exits. The demo checks the saved state before reopening the editor. The first command shows the exported `amber` result at 2:7. The second restores only the file. Use `:qa!` to leave each demo.

The panel stays read-only and starts unfocused. [Opt in to saving and restoring separately](src/cli/README.md#save-one-exported-search-result).

## Try a restored search panel

Run the [disposable demo](phase95g31/controls.py) with the two binaries in `bin/`.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g31" python3 -B phase95g31/controls.py --demo
```

The editor opens `ink.txt` with one saved match on the right. Press `l` to check that the cursor moves in the editor. Press Ctrl-W then `w` to focus the panel. Enter leaves the file alone. Press `q` to close the panel and `:qa!` to exit.

This older example seeds a private session. The [two-launch demo](#save-an-exported-search-result) creates its state through a real export. See [permissions and limits](src/cli/README.md#restore-one-search-result).

## Switch both project search filters

In Find in Files, **Ctrl-E** switches hidden and ignored files together. It appears only when the command has both permissions. Try it in the [disposable project](examples/search-combined/preview.py).

```fish
env -u NO_COLOR python3 -B examples/search-combined/preview.py
```

1. **Search.** Run `:ProjectSearch` and type `sky.stroke`. The matching file is both hidden and ignored.
2. **Include both.** Ctrl-E shows three matches in `.cache/brush.rs`. Alt-R makes the dot literal, leaving two calls.
3. **Hide both.** Ctrl-E clears both visibility filters and keeps literal matching. F6 restores regex.
4. **Try a mixed state.** Press Alt-I, then Ctrl-E. Since hidden files were off, Ctrl-E enables both filters.

Escape dismisses the picker. Use `:qa!` to quit. Read [permissions and saved settings](src/cli/README.md#switch-both-project-search-filters) before granting access to a plugin.

## Search ignored project files

Try Alt-I in a disposable Rust project. The [example](examples/search-ignored/preview.py) uses the binaries in `bin/`.

```fish
env -u NO_COLOR python3 -B examples/search-ignored/preview.py
```

1. **Search.** Enter `:ProjectSearch` and type `sky.stroke`. The project ignores `target/`, so the picker starts empty.
2. **Include ignored files.** Press Alt-I. Three matches appear in `target/brush.rs`, including `sky_stroke`.
3. **Match the dot literally.** Alt-R leaves two calls. F6 resets the filters and returns to zero results.
4. **Combine filters.** Press Alt-I, then Alt-H. A fourth match appears in `target/.cache.rs`.

Enter opens the selected match. Escape dismisses the picker. Use `:qa!` to quit. Read [what the plugin can see](src/cli/README.md#search-ignored-project-files) before enabling this in a real project.

## Search hidden project files

Try this in a temporary Rust project with the editor and worker from `bin/`.

```fish
env -u NO_COLOR python3 -B examples/search-hidden/preview.py
```

1. **Search.** Enter `:ProjectSearch` and type `sky.stroke`. The picker starts with no matches.
2. **Include hidden files.** Press Alt-H. The `+hidden` badge appears with three matches in `.sky/brush.rs`.
3. **Match the dot literally.** Alt-R leaves two calls. F6 returns to regex and hides the file again.
4. **Open a match.** Press Alt-H, then Enter. Use `:qa!` to leave the temporary project.

See [scope and saved preferences](src/cli/README.md#search-hidden-project-files) before granting this to a plugin in your own project.

## Scroll project search results

After building the editor and plugin worker, run the [temporary 240-match demo](examples/panel-wheel/preview.py) in a mouse-capable terminal.

```fish
env -u NO_COLOR python3 -B examples/panel-wheel/preview.py
```

1. **Search.** Run `:ProjectSearch`, type `sky.stroke` and wait for **240 matches**.
2. **Export.** Press Ctrl-Q, then Escape to focus the results panel.
3. **Scroll.** Roll down one notch over the list. With the default settings, result 4 is at the top and result 7 is highlighted. The editor still shows `start.rs`.
4. **Open.** Press Enter to jump to `ink.rs` at line 18, column 5. You can also double-click any visible match.
5. **Keep editing.** Escape returns focus to the file. If the panel remains visible, scrolling over it keeps the cursor in the file. Ctrl-W w refocuses the list. Press q in the panel to close it and `:qa!` to exit.

The [wheel setting](src/cli/README.md#scroll-an-exported-list) controls the number of rows per notch. Scrolling works on read-only panels too.

## Click a project search result

After building both binaries, run the [disposable two-file demo](examples/panel-mouse/preview.py) in a terminal with mouse support.

```fish
env -u NO_COLOR python3 -B examples/panel-mouse/preview.py
```

1. **Search.** Run `:ProjectSearch` and type `sky.stroke`. Wait for **28 matches**.
2. **Export.** Press Ctrl-Q, then Escape to reveal the results.
3. **Select.** Click the second result, `Clouds`. It highlights while `start.rs` stays open.
4. **Open.** Double-click the third result, `Ridge`. The editor opens `ink.rs` at line 14, column 5. The panel stays focused.
5. **Return.** Escape returns to editing. Click a result to refocus the visible panel, or press Ctrl-W w. Press q to close the panel and `:qa!` to exit.

[Read-only panels](src/cli/README.md#click-an-exported-match) also support selection. Opening a file uses the existing panel opening permission. Mouse reporting can change how you select text in the terminal while the panel is visible.

## Open a match from the results panel

After building both binaries, run the [disposable project](examples/panel-open/preview.py).

```fish
env -u NO_COLOR python3 -B examples/panel-open/preview.py
```

1. **Search.** Run `:ProjectSearch`, type `sky.stroke` and wait for **28 matches**.
2. **Export.** Press Ctrl-Q, then Escape to dismiss the picker. The panel has focus.
3. **Open two matches.** Press j and Enter to jump to `Clouds` at line 13. Press G and Enter to jump to `Stars` at line 39. The panel stays focused.
4. **Edit or close.** Press Escape to return to the editor. Press Ctrl-W w to refocus the panel and q to close it. Use `:qa!` to exit.

This demo enables [panel navigation](src/cli/README.md#open-an-exported-match). The read-only example below keeps Enter disabled.

## Keep Find in Files results beside the editor

After building both binaries, start a [temporary Rust project](examples/search-panel/preview.py).

```fish
env -u NO_COLOR python3 -B examples/search-panel/preview.py
```

1. **Find the calls.** Run `:ProjectSearch` and type `sky.stroke`. Wait for **28 matches**.
2. **Export the results.** Press Ctrl-Q. The picker stays open over the list. Press Escape to focus the panel.
3. **Browse the snapshot.** Move with j and k. Press G for `Stars` or g for `Sky`. Enter leaves the document alone.
4. **Return to editing.** Escape puts the cursor back in the file. Ctrl-W w refocuses the panel. Press q there to close it, then `:qa!` to exit.

Only the [authorized picker](src/cli/README.md#export-project-search-results) uses Ctrl-Q for export. Elsewhere Ctrl-Q asks to quit and checks for unsaved changes. Absolute paths share 64 columns with the matching text, so long paths can hide the end of a row.

## Show or hide a search preview

After building both binaries, try the [temporary Rust project](examples/search-preview/preview.py).

```fish
env -u NO_COLOR python3 -B examples/search-preview/preview.py
```

1. **Search.** Enter `:ProjectSearch` and type `sky.stroke`. The picker finds 18 calls.
2. **Hide the preview.** Press Alt-P or F4. An 80×24 terminal now shows 13 matches instead of six.
3. **Move down a page.** Press Ctrl-F. At 80×24 the selection moves to match 14, labeled `Foam`.
4. **Show the preview.** Press either shortcut again. The preview follows the same match. Enter opens it at line 25, column 5. Run `:qa!` to quit.

The [project search grant](src/cli/README.md#show-or-hide-a-search-preview) already covers preview visibility. Each new picker starts with the preview enabled.

## Switch between regex and literal search

After building both binaries, try the [temporary Rust project](examples/literal-search/preview.py).

```fish
env -u NO_COLOR python3 -B examples/literal-search/preview.py
```

1. **Search.** Enter `:ProjectSearch` and type `sky.stroke`. The dot matches any character, so the two calls and `sky_stroke` all appear.
2. **Press Alt-R.** The picker shows `literal` and keeps only the two calls containing an actual dot.
3. **Switch back.** Press Alt-R again to restore the three regex matches. Escape closes the picker and keeps the confirmed mode. Use `:qa!` to exit.

The [toggle permission](src/cli/README.md#switch-between-regex-and-literal-search) is independent of permissions to open a result or split a pane.

## Recall a project search

After building the editor and the plugin worker, try the [temporary project](examples/query-history/preview.py). It starts with two sample searches.

```fish
env -u NO_COLOR python3 -B examples/query-history/preview.py
```

1. **Start a draft.** Enter `:ProjectSearch` and type `sky`. You should see three matches.
2. **Browse older searches.** Press Ctrl-H for `stroke` and again for `width`.
3. **Return to the draft.** Press Ctrl-L twice to restore `sky`. Backspace deletes a character.
4. **Open or cancel.** Enter opens a match and remembers the query. Escape cancels. Use `:qa!` to quit.

The picker remembers up to 100 queries per plugin and project root. See [how history is stored](src/cli/README.md#recall-a-project-search).

## Open a result in a split

Run the [split demo](examples/split-result/preview.py) after building the editor and plugin worker. It uses a temporary project.

```fish
env -u NO_COLOR python3 -B examples/split-result/preview.py
```

1. **Find the definition.** Enter `:ProjectSearch` and type `stroke`. Wait for **4 matches**.
2. **Open a split.** Press Ctrl-S to open `canvas.rs` below `main.rs`, or Ctrl-V to open it on the right. The cursor lands at line 8, column 12.
3. **Switch panes.** Press Ctrl-W then `w` to switch focus. Use `:close` on the new pane to return to the source.
4. **Try another match.** Repeat the search and press Down. Enter opens the match in the current pane. Use `:qa!` to quit.

The editor supports two panes. The [split permission](src/cli/README.md#open-a-project-result-in-a-split) applies only to completed search results.

## Open a search result

After building both programs, try the [navigation demo](examples/open-result/preview.py) in a temporary project.

```fish
env -u NO_COLOR python3 -B examples/open-result/preview.py
```

1. **Search.** Enter `:ProjectSearch`, then type `stroke`. Wait for **4 matches**.
2. **Open the definition.** Press Enter on the first row. The picker closes and the current pane shows `canvas.rs` at line 8, column 12.
3. **Return.** Enter `:bp` to go back to `main.rs`. Search again and use Down to highlight a different match.
4. **Cancel.** Escape closes the picker without adding history. Use `:qa!` to leave the demo.

[Opening a result](src/cli/README.md#open-a-project-search-result) requires a separate grant. If the target changed or has unsaved edits, the editor keeps your current file open.

## Find in Files

The [offline demo](examples/find-in-files/preview.py) loads Red’s original `project_search.lua` in a disposable project. Build the editor and plugin worker first.

```fish
env -u NO_COLOR python3 -B examples/find-in-files/preview.py
```

1. **Open the picker.** Enter `:ProjectSearch` and type `stroke`. Four results appear in three files. The generated file under `target/` stays hidden.
2. **Preview a result.** Use Down and Up to move between matching lines.
3. **Refine the regex.** Append `[(]3` to find just `sky.stroke(3)`. Backspace removes a character. Clear the field to clear the results.
4. **Dismiss the picker.** Press Escape or Ctrl-C. Use `:qa!` to exit.

This [read-only search](src/cli/README.md#project-search-permission) uses saved file contents. Enter stays inactive in this demo. Use the [navigation demo](#open-a-search-result) to open results.

## Click a symbol in either pane

After building the editor and plugin worker, launch the [offline demo](examples/split-jumps/preview.py) in a mouse-capable terminal. It uses temporary files and a local outline provider.

```fish
env -u NO_COLOR python3 -B examples/split-jumps/preview.py
```

1. Press `11G` in **canvas.rs**.
2. Enter `:split src/palette.rs` and press `7G` in the lower pane.
3. Click **Brush** in the upper bar. The cursor jumps to its name at line 4, column 10.
4. Click **Color** below. Focus returns to **palette.rs** at line 4, column 10.
5. Enter `:qa!` to exit and discard the temporary project.

Clicking a filename focuses its pane. Only a current symbol can move the cursor to a definition. [Split navigation](src/cli/README.md#clickable-split-symbols) requires its own grant.

## Follow symbols in two panes

The [offline demo](examples/split-symbols/preview.py) starts two temporary Rust files and a local outline provider. Build the editor and plugin worker first.

```fish
env -u NO_COLOR python3 -B examples/split-symbols/preview.py
```

1. Press `11G` in **canvas.rs**. The bar ends with **Brush › clear**.
2. Enter `:split src/palette.rs` and press `7G`. The lower bar ends with **Color › blend**. The upper bar still shows **clear**.
3. Press Ctrl-W then `w` and move the upper cursor. Only that pane’s symbol changes.
4. Use `:close` to keep the other pane or `:qa!` to exit.

To use two views of one file, run `:vsplit` without a path. The two cursors share an outline. The [split symbol permission](src/cli/README.md#symbols-in-split-panes) is read-only and requires an explicit startup file list.

## Try breadcrumbs in split panes

Launch the [temporary two-file project](examples/split-breadcrumbs/preview.py) after building the editor and plugin worker.

```fish
env -u NO_COLOR python3 -B examples/split-breadcrumbs/preview.py
```

1. Type `:vsplit docs/notes.md` and press Enter. The left pane shows **src › canvas.rs** and the right pane shows **docs › notes.md**.
2. Resize the terminal to see each path clip independently. Use Ctrl-W then `w` to move focus.
3. Use `:bn` to change the focused pane’s buffer. Use `:close` to keep the other pane.
4. Try `:split docs/notes.md` for stacked panes. Use `:qa!` to exit the demo.

The [split permission](src/cli/README.md#split-pane-breadcrumbs) is optional. It displays file paths only. The separate single-pane demos below cover symbol lookup and clicks.

## Click a symbol breadcrumb

Run the [offline click demo](examples/breadcrumb-jumps/preview.py) in a terminal that supports mouse reporting. It creates a temporary Rust file and uses a local outline provider.

```fish
env -u NO_COLOR python3 -B examples/breadcrumb-jumps/preview.py
```

1. Press `7G`. The top row shows **canvas › Brush › stroke**.
2. Click **Brush**. The cursor lands on its name on line 4, column 10.
3. Press `11G` and click **clear** to reach its definition on line 10. Use `:q` to quit.

The [navigation grant](src/cli/README.md#breadcrumb-navigation) is optional. File and symbol breadcrumbs remain read-only unless you grant navigation to the same plugin.

## Try symbol breadcrumbs

Watch the bar above the text follow the cursor from a module into a method. This [offline demo](examples/symbol-breadcrumbs/preview.py) runs Red’s original `barbecue.lua` with a temporary Rust file and a local server that knows its outline. Build the editor and worker first.

```fish
env -u NO_COLOR python3 -B examples/symbol-breadcrumbs/preview.py
```

1. Type `7G` in Normal mode. The file trail expands to **canvas › Brush › stroke**.
2. Type `11G` to see **clear**, then `17G` to leave the module for **main**.
3. Type `gg` to return to **canvas** and `:q` to quit.

The [symbol permission](src/cli/README.md#symbol-breadcrumb-permission) is optional and read-only. The bar works in one pane. Use the [click demo](#click-a-symbol-breadcrumb) for navigation.

## Try file breadcrumbs

Red’s original `barbecue.lua` shows the current directory and file above the text in a single pane. With the editor and worker built, run the [three-file demo](examples/breadcrumbs/preview.py) in a temporary project.

```fish
env -u NO_COLOR python3 -B examples/breadcrumbs/preview.py
```

1. Start at `crates/canvas/src/palette.rs`. Use `:bn` twice to visit the guide and the nested JSON file.
2. Narrow the terminal. The start of the breadcrumb gives way to an ellipsis so you can still see the filename.
3. Use `:bp` to go back. Run `:plugin-unload barbecue` to give the top row back to the editor, then `:q` to exit.

See [breadcrumb permissions and settings](src/cli/README.md#breadcrumb-permission) to use it in a project.

## Try inlay hints

Run this [offline example](examples/inlay-hints/preview.py) with the editor and plugin worker built. It copies Red’s original plugin into a temporary project with a small language server that recognizes the sample expressions.

```fish
env -u NO_COLOR python3 -B examples/inlay-hints/preview.py
```

1. Look at the italic notes after the `let` statements. The last one shows `<- (width,height) => i32`.
2. From the first line, type `10j$i.5` and press Escape. The width changes from `12` to `12.5` and its type hint changes to `f64`.
3. Run `:plugin-unload inlay_hints` to remove the notes. The edited number stays. Use `:q!` to exit.

See [inlay hint permissions](src/cli/README.md#inlay-hint-permission) to enable the plugin with your own language server.

## Find references

Run the [two-file example](examples/references/preview.py) with both binaries built. It uses Red’s original Lua plugin and a local word index in a temporary folder.

```fish
env -u NO_COLOR python3 -B examples/references/preview.py
```

1. Wait for `Loaded lsp_symbols`. Press `w` to move onto `distance`, then run `:LspReferences`.
2. Type `geometry` to see the import and the call. Press F4 or Alt-P to hide or show the preview.
3. Press Down, then Enter. The editor jumps to the call in `geometry.rs` at 4:18. Use `:q` to exit.

See [reference permissions](src/cli/README.md#reference-permission) to use a language server with your own files.

## Search symbols across files

Run this [disposable example](examples/workspace-symbols/preview.py) with the pinned reference and both binaries available. It starts the original Red `lsp_symbols.lua` and a local language server for two Rust files.

```fish
env -u NO_COLOR python3 -B examples/workspace-symbols/preview.py
```

Wait for `Loaded lsp_symbols`. Run `:LspWorkspaceSymbols`, type `distance`, and press Enter to jump from `main.rs` to `geometry.rs`. Search for `main` to come back. Escape cancels and `:q` closes the demo. The [workspace symbol permission](src/cli/README.md#workspace-symbol-permission) limits results to files explicitly opened at startup under the root.

## Navigate to a document symbol

Use Red's original `lsp_symbols.lua` with the [local demo](examples/symbols/preview.py). It needs the pinned reference and both binaries. The demo runs a small language server against a disposable Rust file.

```fish
env -u NO_COLOR python3 -B examples/symbols/preview.py
```

Run `:LspDocumentSymbols`, type `distance`, and press Enter to jump to the function. Open the picker again and use the arrow keys to preview the fields of `Point`. Escape cancels. Use `:q` to quit.

To try a larger outline with 1,024 functions, run

```fish
env -u NO_COLOR python3 -B examples/outline/preview.py
```

Wait for `Loaded lsp_symbols`, then run `:LspDocumentSymbols` and type `step_1023` while results arrive. Press Enter to jump to line 1,029. You can also navigate by page. The [native guide](src/cli/README.md#document-symbol-permission) describes permissions, icon settings and the 4,096-entry limit.

## Watch language server progress

The original Red `fidget.lua` plugin can display progress in the bottom right of the editor. With both binaries and the pinned reference available, run this disposable demo from the pilot root.

```fish
env -u NO_COLOR python3 -B examples/progress/preview.py
```

Two simulated jobs share a local language server. Move with `j` and `k`, resize the terminal and watch the spinner change to a checkmark. Completed jobs disappear after three seconds. Type `:q` to finish. See [progress permission](src/cli/README.md#progress-permission) for the startup flags.

## Try the indentation guides

With both binaries and the pinned reference available, open a disposable Lua file and the original Red guide and theme plugins.

```fish
env -u NO_COLOR python3 -B examples/guides/preview.py
```

Press `5j` to move into the inner block. Try `:ThemeBrowser`, Down and Escape to preview the light palette. Type `:q` to finish. The [viewport permission](src/cli/README.md#viewport-permission) lets one trusted startup script read logical lines from the focused pane, including unsaved text.

## Save and reopen a session

The [two-launch demo](examples/session-save/preview.py) uses the original Red `session_restore.lua` and disposable text files. With both binaries built and the pinned reference available, run the following in fish.

```fish
env -u NO_COLOR python3 -B examples/session-save/preview.py
```

1. **Move to a file.** Type `:bn` and press Enter to open `notes.txt`. Type `jjll` to move to line 3, column 3.
2. **Save the session.** Type `:q` and press Enter. The editor records the clean file positions. The demo starts a second editor with no file arguments.
3. **Check the result.** You should see `notes.txt` at the same position. Use `:bp` to see `welcome.md`, then `:q` to finish. The temporary directory is removed on exit.

**Session saving never saves document edits.** A forced quit discards unsaved edits and leaves those buffers out of the next session. The [native guide](src/cli/README.md#save-a-session-on-exit) explains the separate save and restore permissions.

## Try session restore

With the pinned Red checkout and both executables built, run the [disposable session demo](examples/session/preview.py) from the repository root.

```fish
env -u NO_COLOR python3 -B examples/session/preview.py
```

The demo opens Red K1 with no file arguments. The original `session_restore.lua` plugin reads a prepared private snapshot. You should land on line 3, column 12 of `welcome.md`. Type `:bn` to visit `notes.txt` at line 4, column 6. Use `:bp` to return and `:qa!` to quit. The demo removes its temporary directory on exit.

[Restoration is opt-in](src/cli/README.md#session-restore). Supplying any file at startup takes priority. This restore-only example reads a prepared session and leaves it unchanged. Saving on exit needs a separate grant.

## Search inside a buffer

Press `/` or `?` in Vim Normal mode. Type a case-sensitive regular expression. Enter commits the preview and Escape restores your original position. Use `n` to repeat, `N` to reverse or `*` to find the word under the cursor. These commands work with plugins off. Use `:noh` to hide the highlights and `n` to show them again.

To try Red's unchanged `cool_search` plugin, build both executables and run this from the repository root.

```fish
env -u NO_COLOR ./bin/red-k1 --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin reference/plugins/cool_search.lua src/editor.k1 src/app.k1
```

Try `/fn` followed by Enter and `2n`. The matches stay highlighted during navigation. Moving with `j` or entering Insert clears them. The [plugin](reports/phase-9.5-g-2/README.md) runs without access to your search text.

## Try Red's bundled pickers

With the pinned Red checkout under `reference/` and both executables built, run the two original scripts unchanged.

```fish
env -u NO_COLOR ./bin/red-k1 --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin reference/plugins/buffer_picker.lua \
    --plugin reference/plugins/theme_browser.lua \
    --grant-workspace buffer_picker/BufferPicker src/editor.k1 src/app.k1
```

- **`:BufferPicker`** lists recent buffers and previews the selected line, including unsaved changes. Type `app` to filter. Press Enter to switch or use Ctrl-S or Ctrl-V for a horizontal or vertical split. F4 or Alt-P toggles the preview.
- **`:ThemeBrowser`** previews Red and Red Light as you move with the arrow keys. Enter keeps the choice for this session. Escape restores the previous theme.

A workspace grant also permits buffer edits. Only grant it to a trusted script. See the [compatibility report](reports/phase-9.5-g-1/README.md) for all 13 bundled plugins and the remaining limitations.

## Try a document edit

Phase 9.5A runs [Red's original Lua edit example](examples/plugins/edit.lua). After building both executables, run the following from the repository root. It opens a scratch buffer.

```fish
env -u NO_COLOR ./bin/red-k1 --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin examples/plugins/edit.lua \
    --grant-documents edit/MarkDocument --grant-documents edit/UnmarkDocument
```

Press `i`, type `雪`, then press Escape. Run `:MarkDocument` to insert `✓ ` and `:UnmarkDocument` to undo just that change. Use `:q!` to discard the scratch buffer. See [document permissions](src/cli/README.md#document-permissions) before using this with a file.

## Inspect open buffers

The [workspace example](examples/plugins/workspace.lua) shows how an authorized Lua command can inspect unsaved text without switching buffers. Rebuild the editor and the optional worker together. Use disposable files while trying a new plugin. **A workspace grant permits edits to any open buffer.**

```fish
env -u NO_COLOR ./scripts/build.sh
env -u NO_COLOR ./scripts/build-plugins.sh
env -u NO_COLOR ./bin/red-k1 --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin examples/plugins/workspace.lua \
    --grant-workspace workspace/PeekBuffer \
    --grant-workspace workspace/OtherBuffer \
    --grant-workspace workspace/WorkspaceSummary \
    src/editor.k1 src/app.k1
```

Use `:PeekBuffer` to see the other file's status, byte count and revision. Use `:OtherBuffer` to switch, then `:WorkspaceSummary` to count open and modified files and history entries. The [workspace API](src/cli/README.md#workspace-permissions) describes the data these commands receive.

## Try a local package

The [visits package](examples/packages/visits/src/main.lua) imports a [message formatter](examples/packages/visits/lib/message.lua) and keeps two counters. K1 discovers the package through its [manifest](examples/packages/visits/red-plugin.toml). Rebuild the editor and worker together, then run these commands from the checkout in fish.

```fish
env -u NO_COLOR ./scripts/build.sh
env -u NO_COLOR ./scripts/build-plugins.sh
set visits_dir (mktemp -d)
env -u NO_COLOR ./bin/red-k1 --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin-dir examples/packages --plugin-state "$visits_dir/state.json"
```

1. Run `:Visit`. The first call activates the package and shows one visit this session and one total.
2. Run `:plugin-reload visits`, then `:Visit`. Both counters reach two. The replacement imported the session count.
3. Quit with `:q` and repeat just the editor command with the same `visits_dir`. Run `:Visits`. The session starts at zero and the total stays at two.

Omit `--plugin-state` to keep all data in memory. See [package loading and limits](src/cli/README.md#local-packages).

## Try plugin dialogs

Use [Red's original picker](examples/dialogs/picker.lua) and [the notes plugin](examples/dialogs/notes.lua) with disposable files. Build both programs as described [above](#try-a-local-package), then run this from the checkout in fish.

```fish
set dialog_dir (mktemp -d)
cp examples/dialogs/notes.lua examples/dialogs/picker.lua "$dialog_dir/"
printf 'Try :InsertNote, :Compose and :JumpBuffer\n' > "$dialog_dir/welcome.md"
env -u NO_COLOR ./bin/red-k1 --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin "$dialog_dir/picker.lua" --plugin "$dialog_dir/notes.lua" \
    --grant-workspace picker/JumpBuffer --grant-documents notes/InsertNote \
    "$dialog_dir/welcome.md" "$dialog_dir/notes.lua" "$dialog_dir/picker.lua"
```

1. Run `:InsertNote`. Select **Question**, type a question and press Enter. The confirmation starts on **Cancel**. Press `y` to insert the line. Press `u` to undo it.
2. Run `:Compose` and type a draft. Enter shows the submitted text in the message area. Escape twice cancels.
3. Run `:JumpBuffer`, type `notes` and press Enter to open the Lua source. Run `:qa!` to discard unsaved changes and quit.

The workspace grant permits access to every open buffer. Only grant it to trusted plugins. See [dialog keys and limits](src/cli/README.md#plugin-dialogs).

## Try local plugin services

Build both programs as in [the package example](#try-a-local-package). These fish commands create a disposable workspace and grant access to two read-only commands and one fixed tool invocation.

```fish
set service_dir (mktemp -d)
mkdir "$service_dir/src"
printf 'Follow the comet after sunset.\n' > "$service_dir/notes.md"
printf 'let comet = "sky"\n' > "$service_dir/src/sky.k1"
env -u NO_COLOR ./bin/red-k1 --root "$service_dir" --plugin-host "$PWD/bin/red-k1-plugins" \
    --plugin examples/services/debounce.lua --plugin examples/services/version.lua \
    --plugin examples/services/workspace.lua \
    --grant-process version/git=/usr/bin/git --process-arg --version \
    --grant-files workspace/FindText --grant-files workspace/BrowseFolder \
    "$service_dir/notes.md" "$service_dir/src/sky.k1"
```

- Run `:FindText` and type `comet`. Choose a match to display the filename, line and byte column. Escape cancels a pending search.
- Run `:BrowseFolder` to inspect the workspace root. Choosing an entry displays its kind and path.
- Run `:GitVersion` to stream the output of `/usr/bin/git --version`. The [upstream script](examples/services/version.lua) has permission for those exact arguments.
- Move the cursor several times and stop. [Red's debounce example](examples/services/debounce.lua) waits for 40 ms of quiet before reporting the current mode.

Only use trusted workers, scripts and executables. See [service permissions](src/cli/README.md#local-plugin-services) before granting access to a project.

## Try a local agent

The [scripted provider](examples/agent/provider.py) runs offline. It demonstrates streaming, file permissions, a reviewed edit and cancellation without a model or account. **Approving a save writes the file.** Run these fish commands from the checkout to create a disposable copy.

```fish
env -u NO_COLOR ./scripts/build.sh
env -u NO_COLOR ./scripts/build-plugins.sh
set agent_dir (mktemp -d)
printf '# Release note / draft\n\nTry :ask edit\n' > "$agent_dir/doc.md"
env -u NO_COLOR ./bin/red-k1 --root "$agent_dir" \
    --agent-provider "$PWD/examples/agent/provider.py" \
    --agent-read doc.md --agent-write doc.md \
    --plugin-host "$PWD/bin/red-k1-plugins" --plugin examples/agent/assistant.lua \
    --grant-agent assistant/AskLocal "$agent_dir/doc.md"
```

1. Run `:ask hello` twice. The reply streams in two parts and the turn number advances.
2. Run `:ask edit`. Press `y` to share the first line. Check the proposed change from `draft` to `ready`. Press `y` again to apply it and save the copy. Enter or Escape declines the current request.
3. Press `u` to undo the edit in memory. Use `:w` to save the restored text.
4. Run `:ask slow` and press Escape in Normal mode to stop it. Use `:agent-reset` before switching between a user session and a plugin session.
5. Run `:AskLocal` and press Enter. The [Lua command](examples/agent/assistant.lua) starts a session of its own. Run `:ShowTurn` to inspect its events.

See [local agent permissions](src/cli/README.md#local-agent-permissions). Existing `:agent OWNER/COMMAND` calls still use the read-only plugin tool path.

## Read the editor

Start at [main.k1](src/main.k1#L910) for the process entry point, [workspace.k1](src/cli/workspace.k1) for open buffers and [editor.k1](src/editor.k1) for the shared editing core. Follow a keypress through [app.k1](src/app.k1) and [the renderer](src/ui/render.k1). [The source map](src/README.md) describes the module boundaries.

| Question | Start here |
| --- | --- |
| Where does a key become an edit? | [Vim](src/editor/vim.k1), [Helix](src/editor/helix.k1) and [motions](src/editor/motions.k1) |
| Who changes the document? | [File buffer](src/buffer.k1), [history session](src/history/session.k1) and [storage](src/storage/document.k1) |
| Where do split cursors and scroll positions live? | [Windows](src/window.k1) and [wrapping](src/wrap.k1) |
| How is a screen drawn? | [Display](src/app.k1), [renderer](src/ui/render.k1) and [grid](src/ui/grid.k1) |
| Where are the language tools? | [Workspace commands](src/cli/tools.k1), [highlighting](src/language/syntax.k1), [search](src/language/search.k1) and [LSP](src/language/server.k1) |
| How does a plugin run? | [Registry](src/plugins/registry.k1), [callbacks](src/plugins/dispatch.k1) and [the VM boundary](src/plugins/protocol.k1) |
| How does a package reload? | [Package paths](src/plugins/packages.k1), [lifecycle](src/plugins/lifecycle.k1) and [owner storage](src/plugins/storage.k1) |
| How does a plugin receive a selection? | [Dialog ownership](src/plugins/dialog-host.k1), [input](src/plugins/dialog-input.k1) and [rendering](src/ui/dialog.k1) |
| Where do timers and jobs run? | [Service scheduler](src/plugins/services.k1), [file queries](src/plugins/file-queries.k1) and [process transport](src/platform/jobs.c) |
| Who authorizes an agent edit? | [Session](src/agent/session.k1), [approval](src/agent/approval.k1), [tool arguments](src/agent/files.k1) and [line changes](src/editor/line-hunks.k1) |
| Where are the Rust comparison drivers? | [Migration guide](migration/README.md) |

## Branches

Keep completed work in `main`. At the end of every phase, commit the final report and preserve that exact commit as `phase-N`. Leave earlier milestones fixed and continue on `main`. Run `env -u NO_COLOR python3 scripts/complete_phase.py N` from the clean pilot checkout. This command works locally and checks that every completed milestone is an ancestor of `main`.

| Snapshot | Contents |
| --- | --- |
| `phase-0` | [Rust baseline](reports/phase-0.md) |
| `phase-1` | [Detached paste](reports/phase-1/README.md) |
| `phase-2` | [Text coordinates and layout](reports/phase-2/README.md) |
| `phase-3` | [Document buffer and snapshots](reports/phase-3/README.md) |
| `phase-4` | [Transactions and branching history](reports/phase-4/README.md) |
| `phase-5` | [Vim and Helix keyboard editing](reports/phase-5/README.md) |
| `phase-6` | [Terminal grid, splits, scrolling and interactive preview](reports/phase-6/README.md) |
| `phase-6.5` | [Editor architecture and keyboard corrections](reports/phase-6.5/README.md) |
| `phase-7` | [Native terminal, buffers and file operations](reports/phase-7/README.md) |
| `phase-8` | [Workspace search, syntax colors, formatting and language servers](reports/phase-8/README.md) |
| `phase-8.1` | [Read symlinked settings](src/cli/README.md#settings) while preserving file protections |
| `phase-9` | [Opt-in Lua and Husk plugins and read-only agent commands](reports/phase-9/README.md) |
| `phase-9.5-plan` | [Revised roadmap](ROADMAP.md) and [API inventory](migration/phase95/coverage.tsv) |
| `phase-9.5-a` | [First batch of Phase 9.5](reports/phase-9.5-a/README.md) covering active document requests |
| `phase-9.5-b` | [Editor state, open buffers and event delivery](reports/phase-9.5-b/README.md) |
| `phase-9.5-c` | [Local packages, module loading, configuration, storage and reload](reports/phase-9.5-c/README.md) |
| `phase-9.5-d` | [Interactive Lua pickers, text input, confirmations and composers](reports/phase-9.5-d/README.md) |
| `phase-9.5-e` | [Plugin timers, local process streams and file queries](reports/phase-9.5-e/README.md) |
| `phase-9.5-f` | [Controlled local agent turns, file tools and approval](reports/phase-9.5-f/README.md) |
| `phase-9.5-g-1` | [Unchanged buffer and theme pickers, first blockers for all bundled plugins](reports/phase-9.5-g-1/README.md) |
| `phase-9.5-g-2` | [Vim document search and the unchanged cool_search plugin](reports/phase-9.5-g-2/README.md) |
| `phase-9.5-g-3` | [Session readiness and guarded startup restore](reports/phase-9.5-g-3/README.md) |
| `phase-9.5-g-4` | [Save clean sessions on exit and reopen them](reports/phase-9.5-g-4/README.md) |
| `phase-9.5-g-5` | [Draw indentation guides in the focused pane](reports/phase-9.5-g-5/README.md) |
| `phase-9.5-g-6` | [Show language server progress with Red's fidget plugin](reports/phase-9.5-g-6/README.md) |
| `phase-9.5-g-7` | [Filter the active document's symbols and jump to a selection](reports/phase-9.5-g-7/README.md) |
| `phase-9.5-g-8` | [Filter and select larger outlines while they load](reports/phase-9.5-g-8/README.md) |
| `phase-9.5-g-9` | [Search symbols across authorized startup files](reports/phase-9.5-g-9/README.md) |
| `phase-9.5-g-10` | [Find references and follow a use across open files](reports/phase-9.5-g-10/README.md) |
| `phase-9.5-g-11` | [Show type and parameter hints at the ends of lines](reports/phase-9.5-g-11/README.md) |
| `phase-9.5-g-12` | [Show file breadcrumbs above a single pane](reports/phase-9.5-g-12/README.md) |
| `phase-9.5-g-13` | [Follow the enclosing symbols as the cursor moves](reports/phase-9.5-g-13/README.md) |
| `phase-9.5-g-14` | [Click an enclosing symbol to jump to its name](reports/phase-9.5-g-14/README.md) |
| `phase-9.5-g-15` | [Show independent file trails in split panes](reports/phase-9.5-g-15/README.md) |
| `phase-9.5-g-16` | [Follow independent symbols in two panes](reports/phase-9.5-g-16/README.md) |
| `phase-9.5-g-17` | [Click an enclosing symbol in either pane](reports/phase-9.5-g-17/README.md) |
| `phase-9.5-g-17-colors` | [Match the editor background across both split headers and the divider](tests/split_colors.py) |
| `phase-9.5-g-18` | [Find matching lines in saved project files](reports/phase-9.5-g-18/README.md) |
| `phase-9.5-g-19` | [Open a selected result in the current pane](reports/phase-9.5-g-19/README.md) |
| `phase-9.5-g-20` | [Open a search result below or on the right](reports/phase-9.5-g-20/README.md) |
| `phase-9.5-g-21` | [Recall previous searches and restore a draft](reports/phase-9.5-g-21/README.md) |
| `phase-9.5-g-22` | [Toggle regex and literal matching](reports/phase-9.5-g-22/README.md) |
| `phase-9.5-g-23` | [Show or hide the selected search preview](reports/phase-9.5-g-23/README.md) |
| `phase-9.5-g-24` | [Keep completed searches in a read-only results panel](reports/phase-9.5-g-24/README.md) |
| `phase-9.5-g-25` | [Open exported results in the current pane](reports/phase-9.5-g-25/README.md) |
| `phase-9.5-g-26` | [Select and open results with the mouse](reports/phase-9.5-g-26/README.md) |
| `phase-9.5-g-27` | [Scroll project search results with the wheel](reports/phase-9.5-g-27/README.md) |
| `phase-9.5-g-28` | [Search hidden files and reset filters](reports/phase-9.5-g-28/README.md) |
| `phase-9.5-g-29` | [Search ignored project files](reports/phase-9.5-g-29/README.md) |
| `phase-9.5-g-30` | [Toggle both visibility filters with Ctrl-E](reports/phase-9.5-g-30/README.md) |
| `phase-9.5-g-31` | [Restore one read-only search result](reports/phase-9.5-g-31/README.md) |
| `phase-9.5-g-32` | [Save and reopen an exported search result](reports/phase-9.5-g-32/README.md) |
| `phase-9.5-g-33` | [Inspect edits with AgentHistory](reports/phase-9.5-g-33/README.md) |
| `phase-9.5-g-34` | [GitDashboard status demo (fixture only)](reports/phase-9.5-g-34/README.md) |
| `phase-9.5-g-35` | [Read-only directory panels and NeoTree](reports/phase-9.5-g-35/README.md) |
| `phase-9.5-g-36` | [Lua value helper verification](reports/phase-9.5-g-36/README.md) |

## Earlier in-memory preview

The [Phase 6 preview](phase6/README.md) remains available for comparison. Run `env -u NO_COLOR python3 -B phase6/show.py` after building its test driver. Only this earlier preview uses a Python host and discards edits on Ctrl-Q.

## Inspect earlier phases

Run `env -u NO_COLOR python3 -B phase5/show.py` to follow a Unicode edit, counted deletion, undo and redo. Choose `macro-append-0` or `helix-selection` to see how replay or selections work. Try your own keys with `env -u NO_COLOR python3 -B phase5/show.py --text abc --keys 'iHi<Esc>0xu<C-r>'`. See the [Phase 5 instructions](phase5/README.md).

Run `env -u NO_COLOR python3 -B phase4/show.py` to follow two redo branches and restore an unfinished edit from a checkpoint. Use `--paste` to compare multiline paste and undo with a recorded Red session. See the [Phase 4 instructions](phase4/README.md).

Run `env -u NO_COLOR python3 -B phase3/show.py` to edit a document and read a snapshot. Run `env -u NO_COLOR python3 -B phase3/journey.py` to replay a paste across all three K1 components. See the [Phase 3 build instructions](phase3/README.md).

Use `env -u NO_COLOR python3 -B phase2/show.py` to inspect byte, scalar, UTF-16 and cell positions in a mixed Unicode example. The [Phase 2 instructions](phase2/README.md) cover rebuilding and verifying it.

The [Phase 0 report](reports/phase-0.md), [migration plan and K1 conventions](MIGRATION.md) and [comparison contract](specification/contract.md) remain the original reference. Their status text describes the baseline milestone. The [visible manifest](specification/visible.json) and [Rust trace](specification/rust.jsonl) let a reviewer inspect expected behavior without building an editor.

## Reproduce on this Mac

These commands reproduce the Rust reference. Continue with [Phase 1](phase1/README.md) to run the K1 component and the mixed editor.

Run from this repository in fish. The existing checkout lives under `reference/`. The build requires the pinned Red source, Rust and Cargo 1.99.1, the macOS SDK and Python 3.11 or later. The scripts use Python's standard library.

```fish
env -u NO_COLOR python3 -B verification/build.py
env -u NO_COLOR python3 -B verification/run.py
env -u NO_COLOR python3 -B verification/compare.py specification/rust.jsonl .work/runs/release-2.jsonl
env -u NO_COLOR python3 -B verification/terminal.py
```

If the binaries are already built, start at the second command. The runner fails on any unexpected difference. It also challenges the comparator on deliberately corrupted copies. Read `.work/runs/summary.json` for the build hashes, matrix, fault results and retained capacities. Each run writes its own JSONL file and allocation counters under `.work/runs/`.

On another checkout, create the linked reference once. Set the two paths for that machine and use an unused local branch name.

```fish
set pilot_root (pwd)
set red_repo /Users/felipe.coury/code/red
env -u NO_COLOR wt -C "$red_repo" switch --create red-k1-pilot-reference --base 705bf1bd203f49d99aeedd9468bad19a1ffa54bd --path "$pilot_root/reference" --no-hooks --no-cd
```

The [build script](verification/build.py) builds the pristine CLI for Unix socket checks. It also stages tracked source in `.work/observed/`, adds five observation points, and compiles the [probe](verification/probe.rs) with Red's production sender and in-memory LSP fixture. Both builds use Cargo's lock file. The source checkout must stay clean. Give the two source trees separate Cargo target directories. Reusing one can silently link the unchanged library into the probe.

The [terminal check](verification/terminal.py) runs Red's own bracketed-paste replay through a real PTY in both modes. It checks saved bytes and full and incremental synchronization with a local LSP fixture. These four checks are separate from the detached matrix. Its only change to the disposable script is disabling update and clipboard services. Read `.work/terminal.json` for the results.

## Review the evidence

1. **Read one journey.** Pick `P08-undo-redo` in [cases.py](verification/cases.py). Follow it through [the independent checks](verification/checks.py) and the trace. Use the command below for readable JSON.
2. **Check a failure.** Look at `P06-overflow` for the direct core error and `P06-wire-overflow` for client disconnection and recovery.
3. **Check the comparator.** [compare.py](verification/compare.py) rejects wrong values, errors, case sets and fixture names. [wire.py](verification/wire.py) validates and canonicalizes the temporary save path before hashing frames.
4. **Protect the baseline.** Run `env -u NO_COLOR shasum -a 256 -c specification/protected.sha256` before handing work to another agent. Compare again after the handoff.

```fish
env -u NO_COLOR python3 -c 'import json,sys; print(json.dumps(next(r for r in map(json.loads,sys.stdin) if r["id"] == "P08-undo-redo"), indent=2, ensure_ascii=False))' < specification/rust.jsonl
```

## Coordinator only

- `verification/run.py --smoke` runs an unscored debug pass. The default command checks the full matrix against the saved baseline.
- `verification/run.py --freeze` is for the first baseline only. It refuses to replace an existing one. Version a new contract if observations must change.
- `verification/holdout.py --reserve` generates one private cohort, verifies it twice per Rust mode and publishes only commitments. Rerun `env -u NO_COLOR python3 -B verification/holdout.py` on the original coordinator machine. Keep the local cohort outside translator and reviewer workspaces. Loss of the local cohort requires a fresh cohort before blind scoring.
- Phase 1 used the original reserved cohort. Give later candidates fresh private inputs and an independent adapter. Keep private data out of Git and give translators only the visible materials.
