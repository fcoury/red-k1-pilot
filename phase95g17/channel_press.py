"""Exercise the real Lua action against current, reordered and forged split snapshots."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_press import WORK, host, fixed, require
from reference_press import PROFILES, FIRST, OTHER
from channel_scopes import projection, begin, answer, response, exchange, event
from channel_jump import ACTION


def setup(shared=False):
    v = projection(shared)
    v["sibling"]["cursor"].update(x=8, y=2, lsp_character=8)
    flow = begin(v)
    flow[0]["breadcrumbs"]["split_jumps"] = True
    if shared:
        flow.extend([answer(v, 3, 2, 0), response(3, 1, [1]), response(3, 2, [1, 2, 3])])
    else:
        flow.extend(
            [
                answer(v, 3, 3, 0),
                response(3, 1, [1]),
                answer(v, 4, 4, 1),
                response(4, 1, [1]),
                response(4, 2, [1, 2, 3]),
            ]
        )
    return v, flow


def click(v, slot=1, segment="symbol:id:1"):
    active, other = (v["sibling"], v["window"]) if slot else (v["window"], v["sibling"])
    snapshot = dict(v, window=dict(active), sibling=dict(other))
    return event(5, ACTION, snapshot, window_id=active["window_id"], segment_id=segment)


def check(vm):
    outcomes = []
    for shared in (False, True):
        v, flow = setup(shared)
        for slot, ident, line, col in [(1, 1, 1, 4), (1, 2, 2, 8), (0, 0, 0, 0)]:
            replies = exchange(vm, [*flow, click(v, slot, "symbol:id:" + str(ident))])
            target = dict(
                path=FIRST if shared or slot == 0 else OTHER,
                line=line,
                column=col,
                column_encoding="utf-16",
            )
            require(
                replies[-1] == dict(id=5, effects=[], breadcrumb_jump=target),
                f"wrong destination {replies[-1]}",
            )
            outcomes.append(target)
        require("error" in exchange(vm, [*flow, click(v, 0)])[-1], "accepted sibling-only ID")
        del flow[0]["breadcrumbs"]["split_jumps"]
        require("error" in exchange(vm, [*flow, click(v)])[-1], "read-only press")
    v, flow = setup()
    for side in ("window", "sibling"):
        for field, bad in [
            ("document_id", 9),
            ("window_id", 13),
            ("buffer_index", 7),
            ("revision", 2),
            ("breadcrumb_components", ["new.rs"]),
            ("cursor", dict(x=0, y=8, lsp_character=0)),
        ]:
            msg = click(v)
            msg["breadcrumbs"][side][field] = bad
            require("error" in exchange(vm, [*flow, msg])[-1], "substituted " + side + " " + field)
    for indexes in [[], [0], [1], [0, 1, 2], [1, 1], None]:
        msg = click(v)
        msg["breadcrumbs"]["symbol_buffers"] = indexes
        require("error" in exchange(vm, [*flow, msg])[-1], "invalid symbol authorization")
    for change in [
        dict(window_id=0),
        dict(action="jump:1:forged"),
        dict(segment_id="file"),
        dict(segment_id="symbol:id:4"),
    ]:
        msg = click(v)
        msg["payload"].update(change)
        require("error" in exchange(vm, [*flow, msg])[-1], "forged press")
    for key in ("split", "split_symbols", "symbols", "symbol_buffers"):
        msg = setup()[1][0]
        del msg["breadcrumbs"][key]
        require("error" in exchange(vm, [msg])[0], "incomplete grant")
    for change in [
        dict(jumps=True),
        dict(split_jumps=False),
        dict(split_jumps=1),
        dict(split_jumps=None),
    ]:
        msg = setup()[1][0]
        msg["breadcrumbs"].update(change)
        require("error" in exchange(vm, [msg])[0], "unsupported grant")
    return dict(destinations=outcomes, rejections=34)


if __name__ == "__main__":
    fixed()
    checks = {}
    for mode in PROFILES:
        checks[mode] = check(host.worker(mode))
        print(mode, "six authorized selections and 34 rejected actions or grants", flush=True)
    require(checks["debug"] == checks["release"], "worker difference")
    (WORK / "channel.json").write_text(json.dumps(checks, indent=2) + "\n")
