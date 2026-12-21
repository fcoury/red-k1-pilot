"""Visible scenarios. Expand deterministic, bounded inputs in memory, never in source fixtures."""

import json
import tomllib

from build import REF

CHUNK = 128 * 1024
LIMIT = 16 * 1024 * 1024
INITIAL = "end\n"
MULTILINE = "alpha\r\nbeta 👋"
ESC = {"kind": "key", "code": "escape", "modifiers": []}
ENTER = {"kind": "key", "code": "enter", "modifiers": []}


def key(char, *modifiers):
    return {"kind": "key", "code": {"character": char}, "modifiers": list(modifiers)}


def chunk(text, final=False):
    return {"kind": "paste_chunk", "text": text, "final_chunk": final}


def send(text):
    return {"send": text}


def prefix(n):
    # Keep the lines short so this remains a paste test, not a pathological long-line test.
    return ("x" * 63 + "\n") * (n // 64) + "x" * (n % 64)


def scenarios():
    insert = key("i")
    for name, text in [
        ("empty", ""),
        ("ascii", "hello "),
        ("lf", "a\nb"),
        ("cr", "a\rb"),
        ("crlf", "a\r\nb"),
        ("trailing", "a\n"),
    ]:
        yield f"P01-{name}", [insert, send(text)]
    for name, n in [("below", -1), ("exact", 0), ("above", 1)]:
        yield f"P02-{name}", [insert, send(prefix(CHUNK + n))]
    for name, tail, back in [
        ("two", "é!", 1),
        ("three", "漢!", 2),
        ("four", "👋!", 3),
        ("combining", "e\u0301!", 1),
        ("zwj", "👩‍💻!", 4),
        ("crlf", "\r\n!", 1),
    ]:
        yield f"P03-{name}", [insert, send(prefix(CHUNK - back) + tail)]
    yield "P04-final", [insert, chunk("first "), chunk("second "), chunk("last ", True)]
    for name, event in [
        ("appearance", {"kind": "terminal_appearance", "appearance": "Dark"}),
        ("key", key("z")),
        (
            "mouse",
            {"kind": "mouse", "event": {"kind": "Moved", "column": 1, "row": 1, "modifiers": ""}},
        ),
        ("paste", {"kind": "paste", "text": "other "}),
    ]:
        yield f"P05-{name}", [insert, chunk("old "), event, chunk("fresh ", True)]
    yield "P06-overflow", [insert, chunk("x" * LIMIT), chunk("x"), chunk("fresh ", True)]
    yield "P06-cancel", [insert, chunk("x" * LIMIT), key("z"), chunk("fresh ", True)]
    yield "P06-wire-overflow", "overflow"
    yield "P07-reconnect", "drop"
    yield "P08-undo-redo", [insert, send(MULTILINE), ESC, key("u"), key("r", "control")]
    yield "P09-controls", [insert, send('x\0\t\u001b"\\y')]
    for name in ("malformed", "truncated", "oversize", "clipboard"):
        yield f"P09-{name}", name


def sandbox(root):
    # Each case owns its root, config, cache, temporary files, socket, and document.
    conf = root / "red"
    conf.mkdir()
    defaults = tomllib.loads((REF / "default_config.toml").read_text())
    plugins = json.dumps(sorted(defaults["plugins"]))
    config = f"""splash = false
disable_ai = true
show_whats_new = false
fetch_release_notes = false
disabled_plugins = {plugins}
[updates]
mode = "off"
[lsp]
enabled = false
[formatting]
on_save = false
[completion]
auto_trigger = false
[clipboard]
backend = "osc52"
"""
    (conf / "config.toml").write_text(config)
    (root / "fixture.txt").write_bytes(INITIAL.encode())
    return dict(
        HOME=str(root),
        XDG_CONFIG_HOME=str(root),
        XDG_CACHE_HOME=str(root),
        TMPDIR=str(root),
        TERM="xterm-256color",
        TZ="UTC",
        LANG="en_US.UTF-8",
        PATH="/usr/bin:/bin",
        USER="pilot",
    )


def encode(data):
    return json.dumps(data, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode()
