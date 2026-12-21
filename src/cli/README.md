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

The [build script](../../scripts/build.sh) compiles three locked Unicode crates and [the existing data bridge](../../phase2/unicode.rs) into a static archive. K1's [module setup](../build.k1) builds the [POSIX port](../platform/host.c) and links the native executable. The Rust Red checkout and Python are needed only for comparison testing. Use `--debug` on the build script for a debug executable.

## Commands

| Input | Result |
| --- | --- |
| `i`, Escape | Start or end an insert. Paste in Insert mode for one undoable edit. |
| `u`, Ctrl-R | Vim undo and redo. Helix uses `u` and `U`. |
| `:w`, `:w name.txt` | Write the current file or save under a new name. |
| `:w!`, `:w! name.txt` | Explicitly allow overwriting a changed file or existing destination. |
| `:wq` | Save this buffer and quit if every buffer is clean. |
| `:q`, `:qa`, Ctrl-Q | Quit the application after checking for unsaved edits. |
| `:q!`, `:qa!` | Discard **all** unsaved edits and quit. |
| `:e name.txt`, `:e!` | Open or select a path, or discard edits and reload the active file. |
| `:bn`, `:bp` | Select the next or previous open buffer. |
| `:split`, `:vsplit other.txt` | Open a second Vim pane, optionally showing a different file. |
| Ctrl-W then `w`, `:close` | Change focus, or close one pane while keeping the buffer. |

Use a terminal at least 48 columns by 10 rows. The grid is capped at 240 × 100. The editor retains the Phase 6.5 Vim and Helix subsets. Use `--vim` or `--helix` to select a mode and `--` before filenames starting with a dash.

## Settings

[Settings](settings.k1) read the supported single-line root values in `$XDG_CONFIG_HOME/red/config.toml`, falling back to `~/.config/red/config.toml` when XDG_CONFIG_HOME is unset. Use `--config PATH` to choose a file. Run `./bin/red-k1 --check-config` to validate the supported settings without opening a terminal. Tables, language-specific overrides, arbitrary theme files and general TOML syntax are outside the pilot.

```toml
editing_model = "vim"
theme = "red.json"
wrap = true
scrolloff = 3
relative_line_numbers = false
breakindent = true
tabstop = 4
shiftwidth = 4
softtabstop = -1
expandtab = true
smarttab = false
```

The two built-in palettes are `red.json` and `red-light.json`. The preview uses a fixed set of UI roles. There is no syntax highlighting or language server in this phase.

## Where the work happens

- [Input](input.k1) decodes the terminal byte stream. [Commands](commands.k1) handles command-line editing, save requests and view shortcuts.
- [The workspace](workspace.k1) retains one editor and history per document. It routes the active pane and keeps edits in hidden buffers. Both shared panes still use one document.
- [The painter](paint.k1) emits ANSI for changed rows. It copies the previous frame into its own arena before the editor can invalidate borrowed glyphs.
- [File operations](files.k1) compare against the saved baseline, then mark a successful write in the history session. The [host interface](../../phase7/abi.md) handles OS calls.

Use local UTF-8 regular files up to 512 KiB. Saves stage bytes alongside the destination, check for conflicts and replace the name atomically. This changes the inode, requires a writable directory and excludes multiply linked files and symbolic link destinations. A force command still respects those limits. Conflict checks happen at save time. Keep backups when trying the pilot on important files.
