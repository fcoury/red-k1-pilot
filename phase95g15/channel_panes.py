"""Check the original Lua script against one and two window projections."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_panes import WORK, host, fixed, require
from reference_panes import PROFILES
from channel_bar import view, load, event, exchange


def pair(left, right):
    return dict(left, sibling=right["window"])


def grant(v, **settings):
    msg = load(v, **settings)
    msg["breadcrumbs"]["split"] = True
    return msg


def labels(msg):
    result = []
    for key in ("breadcrumb_bar", "sibling_bar"):
        if key not in msg:
            continue
        bar = msg[key]
        result.append(
            None
            if bar is None
            else (bar["window_id"], bar["document_id"], "".join(x["text"] for x in bar["segments"]))
        )
    return result


def check(vm):
    left = view("lib/a.rs", win=0)
    right = view("docs/b.md", index=1, win=7)
    a, b = pair(left, right), pair(right, left)
    first = (0, 1, "lib   a.rs")
    second = (7, 2, "docs   b.md")
    early = [grant(left), event(2, v=left)]
    msgs = exchange(
        vm,
        [
            *early,
            event(3, "window:focused", b),
            event(4, "window:layout_changed", a),
            event(5, "window:focused", b),
            event(6, "window:closed", left, window_id=7),
        ],
    )
    require(
        [labels(m) for m in msgs[1:]]
        == [[first], [second, first], [first, second], [second, first], [first]],
        "pane order",
    )
    for m in msgs[1:]:
        require(not m.get("effects") and "breadcrumb_requests" not in m, "unexpected action")
    both = exchange(vm, [grant(b), event(2, v=b)])[-1]
    require(labels(both) == [second, first], "split activation")
    shared = pair(left, view("lib/a.rs", win=8))
    require(
        labels(exchange(vm, [grant(shared), event(2, v=shared)])[-1]) == [first, (8, 1, first[2])],
        "shared buffer",
    )
    off = exchange(vm, [grant(a, enabled=False), event(2, v=a)])[-1]
    require(labels(off) == [None, None], "disabled")
    blank = exchange(vm, [grant(a, show_file=False, show_directory=False), event(2, v=a)])[-1]
    require(labels(blank) == [(0, 1, ""), (7, 2, "")], "empty")
    require("error" in exchange(vm, [load(a)])[0], "sibling without grant")
    for key, value in [("symbols", True), ("jumps", True), ("split", False), ("split", 1)]:
        bad = grant(a)
        bad["breadcrumbs"][key] = value
        require("error" in exchange(vm, [bad])[0], "invalid grant")
    for change in [
        dict(window_id=0),
        dict(document_id=1),
        dict(buffer_index=0),
        dict(breadcrumb_components=["bad/path"]),
        dict(cursor={}),
        dict(extra=True),
    ]:
        v = dict(a, sibling=dict(a["sibling"], **change))
        require(
            "error" in exchange(vm, [*early, event(3, "window:focused", v)])[-1], "invalid sibling"
        )
    return dict(
        transitions=[labels(m) for m in msgs[1:]],
        split=labels(both),
        shared=True,
        disabled=True,
        blank=True,
        rejected=11,
    )


if __name__ == "__main__":
    fixed()
    report = {}
    for mode in PROFILES:
        report[mode] = check(host.worker(mode))
        print(
            mode,
            "split activation, focus, close, shared files and 11 malformed projections passed",
            flush=True,
        )
    require(report["debug"] == report["release"], "different VM outcomes")
    (WORK / "channel.json").write_text(json.dumps(report, indent=2) + "\n")
