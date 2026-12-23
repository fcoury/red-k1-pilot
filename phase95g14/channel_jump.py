"""Exercise action delivery and ownership against real VM frames."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_jump import WORK, fixed, host, require
from reference_jump import PROFILES
from channel_chain import begin, received, move, view, event, exchange, response, PATH

ACTION = "window_bar:action:barbecue"


def setup():
    init, ready = begin()
    init["breadcrumbs"]["jumps"] = True
    return [init, ready, received(), response(3, 1, [1]), move(4, 2, 8), response(4, 1, [1, 2, 3])]


def click(i=5, segment="symbol:id:1"):
    v = view(PATH)
    v["window"]["cursor"].update(x=8, y=2, lsp_character=8)
    return event(i, ACTION, v, segment_id=segment, window_id=1)


def check(vm):
    flow = setup()
    answers = exchange(vm, [*flow, click(), click(6, "symbol:id:2")])
    parent, leaf = answers[-2:]
    for msg, i, row, col in [(parent, 5, 1, 4), (leaf, 6, 2, 8)]:
        target = dict(path=PATH, line=row, column=col, column_encoding="utf-16")
        require(msg == dict(id=i, effects=[], breadcrumb_jump=target), f"wrong jump {msg}")
    require(
        all("action" not in part for part in answers[-3]["breadcrumb_bar"]["segments"]),
        "action exposed",
    )
    for tag in ["file", "separator:1", "symbol:id:3", "symbol:", "symbol:id:2:forged"]:
        require("error" in exchange(vm, [*flow, click(segment=tag)])[-1], "invalid segment")
    for key, value in [("window_id", 3), ("action", "jump:7:id:1"), ("location", {})]:
        msg = click()
        msg["payload"][key] = value
        require("error" in exchange(vm, [*flow, msg])[-1], "invalid click payload")
    for key, value in [("revision", 1), ("document_id", 2), ("window_id", 2), ("buffer_index", 1)]:
        msg = click()
        msg["breadcrumbs"]["window"][key] = value
        require("error" in exchange(vm, [*flow, msg])[-1], "stale view")
    flow = setup()
    del flow[0]["breadcrumbs"]["jumps"]
    require("error" in exchange(vm, [*flow, click()])[-1], "read-only grant")
    # A handler that fails after proposing a location must not leak its
    # proposal. Also exercise a caught second call and a declined jump.
    registration = 'red.on("window_bar:action:barbecue", M.bar_action)'
    for bad in [
        'error("abort")',
        "pcall(M.bar_action,ctx,event)",
        'red.ui.message("unexpected")',
        "pcall(red.editor.set_cursor_position,0,0)",
    ]:
        flow = setup()
        replacement = f'red.on("{ACTION}", function(ctx,event) M.bar_action(ctx,event) {bad} end)'
        flow[0]["source"] = flow[0]["source"].replace(registration, replacement)
        require("error" in exchange(vm, [*flow, click()])[-1], "partial jump on handler failure")
    flow = setup()
    flow[0]["source"] = flow[0]["source"].replace(
        registration, f'red.on("{ACTION}",function() end)'
    )
    require(
        exchange(vm, [*flow, click()])[-1] == dict(id=5, effects=[], breadcrumb_jump=None),
        "declined jump",
    )
    return dict(parent=parent, leaf=leaf, denied=17, declined=1)


if __name__ == "__main__":
    fixed()
    results = {}
    for mode in PROFILES:
        results[mode] = check(host.worker(mode))
        print(mode, "two exact jumps, one decline and 17 rejections passed", flush=True)
    require(results["debug"] == results["release"], "inconsistent VM output")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
