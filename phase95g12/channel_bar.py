"""Drive the original Lua script through the isolated, framed worker protocol."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_bar import host, require, fixed, WORK
from reference_bar import PLUGIN, PROFILES
from channel_z import exchange


def view(name="src/view/model.rs", index=0, light=False, win=1, revision=0):
    return dict(
        light=light,
        window=dict(
            window_id=win,
            document_id=index + 1,
            buffer_index=index,
            revision=revision,
            breadcrumb_components=name.split("/") if name else [],
            cursor=dict(x=0, y=0, lsp_character=0),
        ),
    )


def load(v, **options):
    return dict(
        id=1,
        op="load",
        language="lua",
        owner="barbecue",
        source=PLUGIN.read_text(),
        breadcrumbs=dict(v, options=options),
    )


def event(i, name="editor:ready", v=None, **payload):
    return dict(id=i, op="event", name=name, payload=payload, breadcrumbs=v or view())


def response(i, n, value):
    return dict(id=i, call=n, response=dict(ok=True, value=value))


def text(msg):
    return "".join(s["text"] for s in msg["breadcrumb_bar"]["segments"])


def check(vm):
    first = view()
    other = view("docs/guide.md", 1)
    init = load(first)
    ready = event(2)
    moved = event(3, "cursor:moved", window_id=1, x=7, y=3, lsp_character=9)
    changed = event(4, "window:buffer_changed", other)
    previous = event(5, "window:buffer_changed", first)
    catalog, a, b, c, d = exchange(vm, [init, ready, moved, changed, previous])
    require(
        "breadcrumb_bar" not in catalog and "window_bar:action:barbecue" in catalog["events"],
        "staging",
    )
    require(
        text(a) == "src  view   model.rs"
        and a["breadcrumb_bar"] == b["breadcrumb_bar"] == d["breadcrumb_bar"],
        "bar cache",
    )
    require(
        c["breadcrumb_bar"]["document_id"] == 2 and text(c) == "docs   guide.md", "window switch"
    )
    require(a["breadcrumb_bar"]["segments"][-2]["fg"] == 0xDEA584, "Rust icon")
    require(
        exchange(vm, [load(first, enabled=False), ready])[-1]
        == dict(id=2, effects=[], breadcrumb_bar=None),
        "close before deferred render",
    )
    require(
        exchange(vm, [load(first, show_file=False, show_directory=False), ready])[-1][
            "breadcrumb_bar"
        ]["segments"]
        == [],
        "blank bar",
    )
    light = view(light=True)
    shown = exchange(vm, [load(light), event(2, v=light)])[-1]
    require(shown["breadcrumb_bar"]["segments"][-2]["fg"] == 0x6F5242, "light icon")
    same = event(3, "window:buffer_changed", view("new/model.rs", 1))
    out = exchange(vm, [load(first, show_directory=False), ready, same])
    require(
        text(out[-1]) == text(out[1]) and out[-1]["breadcrumb_bar"]["document_id"] == 2,
        "equal projection",
    )
    renamed = event(3, "file:saved", view("new/notes.txt"), document_id=1)
    require(
        text(exchange(vm, [init, ready, renamed])[-1]) == "new   notes.txt",
        "same buffer changed path",
    )
    missing = event(3, "window_bar:action:barbecue", action="jump:1:1")
    require("error" in exchange(vm, [init, ready, missing])[-1], "action is not enabled")
    changes = [
        event(3, "buffer:changed"),
        response(3, 1, "t-1"),
        event(4, "buffer:changed"),
        response(4, 1, None),
        response(4, 2, "t-2"),
        event(5, "timeout:callback", timer_id="t-2"),
    ]
    frames = exchange(vm, [init, ready, *changes])
    calls = [(m["method"], m["params"]) for m in frames if "call" in m]
    timer = ("SetTimeout", dict(delay_ms=120))
    require(calls == [timer, ("CancelTimeout", dict(timer_id="t-1")), timer], "debounce order")
    require(text(frames[-1]) == text(a), "refresh")
    invalid = [
        ('edge = "top"', 'edge = "bottom"'),
        ('overflow = "truncate_left"', 'overflow = "truncate_right"'),
        ("priority = 100,", "priority = 200,"),
        ('id = "file", text = file', 'id = "file", action="jump", text=file'),
        ('id = "file", text = file', 'id = "file", text = "bad\\n"'),
        (
            'red.ui.update_window_bar("barbecue", window.window_id',
            'red.ui.update_window_bar("barbecue", 12345',
        ),
    ]
    for before, after in invalid:
        trial = dict(init, source=init["source"].replace(before, after))
        require(
            trial != init and "error" in exchange(vm, [trial])[0], "invalid bar accepted: " + before
        )
    # Saving under another path can invalidate this buffer's guest
    # cache. Other buffers must keep their document IDs.
    probe = dict(
        init,
        source=init["source"].replace(
            'id = "file", text = file,', 'id = "file", text = file .. "/" .. window.document_id,'
        ),
    )
    markers = exchange(
        vm,
        [
            probe,
            ready,
            changed,
            previous,
            event(6, "file:saved", view("new.rs"), document_id=1),
            event(7, "window:buffer_changed", other),
        ],
    )
    require(
        text(markers[2]) == text(markers[-1]) and text(markers[-1]).endswith("/2"),
        "a rename affected another document",
    )
    split = event(3, "window:focused", view("docs/guide.md", 1, win=2))
    closed = event(4, "window:closed", first, window_id=2)
    out = exchange(vm, [init, ready, split, closed])
    require(out[-1]["breadcrumb_bar"] == a["breadcrumb_bar"], "lost surviving window")
    return dict(
        default=a["breadcrumb_bar"],
        light=shown["breadcrumb_bar"],
        calls=calls,
        invalid=len(invalid),
        checked=[
            "activation",
            "switch",
            "cursor",
            "disabled",
            "blank",
            "light",
            "cached-name",
            "save-as",
            "actions",
            "refresh",
        ],
    )


if __name__ == "__main__":
    fixed()
    checks = {}
    for mode in PROFILES:
        checks[mode] = check(host.worker(mode))
        print(mode, "bar grants, rendering, cache and timer checks passed", flush=True)
    require(checks["debug"] == checks["release"], "worker differences")
    (WORK / "channel.json").write_text(json.dumps(checks, indent=2) + "\n")
