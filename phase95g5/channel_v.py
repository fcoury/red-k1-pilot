"""Guest registration, cached effects, color parity and invalidation."""

from pathlib import Path
import json
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_v import WORK, host, require, fixed
from reference_v import PLUGIN, PROFILES
from reference_g import original
from wire import run
from cases_v import DOC


def rgb(r, g, b):
    return {"Rgb": dict(r=r, g=g, b=b)}


def view(line=0, idx=0):
    colors = {
        "editorIndentGuide.background": rgb(28, 28, 34),
        "editorIndentGuide.activeBackground": rgb(42, 42, 50),
    }
    rows = [
        dict(
            line=i, screen_row=i, text=s, first_segment=True, indent_width=len(s) - len(s.lstrip())
        )
        for i, s in enumerate(DOC.splitlines())
    ]
    layout = dict(
        rows=rows,
        cursor=dict(x=0, y=line),
        buffer_index=idx,
        width=80,
        height=22,
        vtop=0,
        indentation=dict(tab_width=4, shift_width=4),
        revision=0,
    )
    return dict(viewport=layout, info=dict(theme=dict(colors=colors)))


def load(source):
    return dict(id=1, op="load", language="lua", owner="indent_guides", source=source)


def check(vm):
    init = load(PLUGIN.read_text())
    require(run(vm, [init])[0].get("error") == "Plugin load failed", "ungranted activation")
    init["view"] = view()
    event = dict(id=2, op="event", name="editor:ready", payload={}, view=view())
    moved = dict(event, id=3, name="cursor:moved", view=view(2), payload={"from": {"y": 0}, "y": 2})
    no_change = dict(moved, id=4, payload={"from": {"y": 2}, "y": 2})
    next_buffer = dict(no_change, id=5, view=view(2, 1))
    shift = dict(next_buffer, id=6, name="viewport:changed")
    theme = dict(shift, id=7, name="theme:changed", view=view(2, 1))
    theme["view"]["info"]["theme"]["colors"]["editorIndentGuide.activeBackground"] = "#D8D3D6"
    catalog, first, active, same, stale, updated, light = run(
        vm, [init, event, moved, no_change, next_buffer, shift, theme]
    )
    require(len(catalog["events"]) == 7 and "decorations" not in catalog, "premature effects")
    require(all(r["priority"] == 1 for r in first["decorations"]), "initial scope")
    require([r["line"] for r in active["decorations"] if r["bold"]] == [2, 3], "active block")
    require(same["decorations"] == active["decorations"], "lost cached rows")
    require(stale["decorations"] == [], "stale replay")
    require(
        updated["decorations"] and all(r["buffer_index"] == 1 for r in updated["decorations"]),
        "wrong target",
    )
    require(any(r["fg"] == 0xD8D3D6 for r in light["decorations"]), "old theme replay")
    require(
        all(
            set(r)
            == {
                "buffer_index",
                "line",
                "column",
                "priority",
                "repeat_linebreak",
                "bold",
                "italic",
                "fg",
                "text",
            }
            and set(r["text"]) <= {"│", " "}
            for r in active["decorations"]
        ),
        "private content echoed",
    )
    return [
        "denied",
        "activation",
        "scope",
        "cached",
        "changed-buffer",
        "viewport",
        "theme",
        "display-only",
    ]


def colors(vm, mode):
    outcomes = []
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for fg, bg, amount in [
            ("#ff0055", "#104055", 0.35),
            ("#FFFFFF", "#333333", 0.65),
            ("#000000", "#ffffff", 0),
            ("#FFFFFF", "#000000", 2),
            ("#bbbbaa", "#090a0b", 0.6),
        ]:
            expr = f'red.color.blend("{fg}","{bg}",{amount})'
            source = (
                """local red=require("red")
red.command{name="Sample",run=function(ctx)
 local c="""
                + expr
                + """
 local data=red.json.encode(c).."/"..tostring(red.color.is_light(c))
 ctx.ui.message(data)
 return data
end}"""
            )
            (root / "trial.lua").write_text(source)
            expected = original(root, mode, "trial.lua", "Sample", files={"a.txt": "data\n"})[
                "result"
            ]
            reply = run(vm, [load(source), dict(id=2, op="command", name="Sample")])[-1]
            require(
                reply["effects"] == [["Print", expected]],
                "color mismatch: " + str((expected, reply)),
            )
            outcomes.append(expected)
    return outcomes


if __name__ == "__main__":
    fixed()
    results = {}
    for mode in PROFILES:
        vm = host.worker(mode)
        results[mode] = dict(guest=check(vm), colors=colors(vm, mode))
        print(mode, "guest effects and five Red color comparisons passed")
    require(results["debug"] == results["release"], "profile drift")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
