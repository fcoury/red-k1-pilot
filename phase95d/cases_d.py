"""Keyboard journeys for the upstream Red plugin fixture and the native K1 terminal."""

import json
from pathlib import Path
import random

TEMPLATE = Path(__file__).resolve().parents[1] / "reference/src/plugin/lua/templates/picker.lua"
FILES = {"first.rs": "first\n", "snow.lua": "雪"}
HEAD = """local red=require("red")
local answer="pending"
local function report(s) answer="["..tostring(s).."]" end
red.command{name="Report",run=function(ctx)ctx.ui.message(answer);return answer end}
red.command{name="Run",run=function(ctx)
"""
TAIL = """
end}
"""
PICK = 'ctx.ui.pick({"Alpha","Beta","Gamma"},{title="Pick item"})'
INPUT = 'ctx.ui.input{title="Field",initial="red"}'
CONFIRM = 'ctx.ui.confirm{title="Proceed",message="Make change?"}'
DETAIL = """local items={{id="red",label="Same",data={rank=1}},{id="blue",label="Same",data={rank=2}}}
local function selected(v) report(v.id.."/"..v.data.rank) end
local function cancelled(v) report(red.json.encode(v)) end
"""


def case(name, body, *screens):
    return dict(name=name, source=HEAD + body + TAIL, screens=list(screens), command="Run")


def screen(title, keys, *visible):
    return dict(title=title, keys=list(keys), visible=list(visible))


def pick(name, keys, expr=PICK, title="Pick item", visible=("Alpha", "Beta")):
    return case(name, f"report({expr})", screen(title, keys, *visible))


def field(name, keys, expr=INPUT):
    return case(name, f"report({expr})", screen("Field", keys))


def yes(name, keys):
    return case(
        name, f"report({CONFIRM})", screen("Proceed", keys, "Make change?", "Accept", "Cancel")
    )


def jump(name, keys):
    return dict(
        name=name,
        source=TEMPLATE.read_text(),
        command="JumpBuffer",
        screens=[screen("Buffers", keys, *FILES)],
    )


def public():
    yield jump("upstream-filter", ["s", "n", "Enter"])
    yield jump("upstream-cancel", ["Escape"])
    yield jump("upstream-down", ["Down", "Enter"])
    for name, keys in [
        ("first", ["Enter"]),
        ("second", ["Down", "Enter"]),
        ("up", ["Up", "Enter"]),
        ("last", ["Down"] * 4 + ["Enter"]),
        ("previous", ["Down", "Down", "Up", "Enter"]),
        ("cancel", ["Escape"]),
        ("tab", ["Tab", "Enter"]),
        ("filter", ["m", "Enter"]),
        ("subsequence", ["b", "t", "Enter"]),
        ("empty-matches", ["z", "Enter", "Escape"]),
        ("restore", ["z", "Backspace", "m", "Enter"]),
    ]:
        yield pick(name, keys)
    yield case(
        "record-label",
        """local v=ctx.ui.pick({{name="Snow",id=4},{name="Sky",id=7}},{title="Lists",label="name"})
report(v.id)""",
        screen("Lists", ["k", "Enter"], "Sky", "Snow"),
    )
    yield case(
        "duplicate",
        DETAIL + 'ctx.ui.open_picker("Choose",items,{},{selected=selected,cancelled=cancelled})',
        screen("Choose", ["Down", "Enter"], "Same"),
    )
    yield case(
        "builder",
        DETAIL + 'ctx.ui.picker{title="Choose",items=items,selected=selected,cancelled=cancelled}',
        screen("Choose", ["Escape"], "Same"),
    )
    for name, keys in [
        ("initial", ["Enter"]),
        ("replace", ["a", "b", "Enter"]),
        ("trim", [" ", "x", " ", "Enter"]),
        ("clear", ["Backspace", "Enter"]),
        ("empty", [" ", "Enter"]),
        ("input-cancel", ["Escape"]),
        ("unicode", ["雪", "é", "Enter"]),
        ("erase", ["雪", "🙂", "Backspace", "Enter"]),
    ]:
        yield field(name, keys)
    for name, keys in [
        ("safe-default", ["Enter"]),
        ("decline", ["n"]),
        ("accept", ["y"]),
        ("accept-upper", ["Y"]),
        ("cancel-confirm", ["Escape"]),
        ("switch", ["h", "Enter"]),
        ("switch-back", ["k", "Tab", "Enter"]),
    ]:
        yield yes(name, keys)
    for name, keys in [
        ("compose", ["x", "Enter"]),
        ("compose-delete", ["Backspace", "Enter"]),
        ("compose-cancel", ["Escape", "Escape"]),
        ("compose-space", [" ", "Enter"]),
    ]:
        yield case(
            name,
            'ctx.ui.open_composer("Compose","draft",red.array(),{submitted=report,cancelled=function() report("closed") end})',
            screen("Compose", keys, "draft"),
        )
    yield case(
        "on-input",
        'ctx.ui.open_input("Text","draft",{submitted=report})',
        screen("Text", ["x", "Enter"], "draft"),
    )
    yield case(
        "on-confirm",
        'ctx.ui.open_confirm("Check","Ready?",{selected=function(v) report(v.id) end})',
        screen("Check", ["y"], "Ready?"),
    )
    yield case(
        "on-cancel",
        'ctx.ui.open_input("Text","draft",{cancelled=function(v) report(red.json.encode(v)) end})',
        screen("Text", ["Escape"], "draft"),
    )
    yield case(
        "chain",
        f"""local item={PICK}
local name={INPUT}
local yes={CONFIRM}
report(item.."/"..name.."/"..tostring(yes))""",
        screen("Pick item", ["Down", "Enter"]),
        screen("Field", ["雪", "Enter"]),
        screen("Proceed", ["y"]),
    )


def variants(seed):
    rng = random.Random(seed)
    for i in range(8):
        word = "x" + str(rng.randrange(1000, 10000))
        yield field(f"typed-{i}", [*word, "Backspace", "雪", "Enter"])
        names = [word + str(j) for j in range(2 + i)]
        values = ",".join(map(json.dumps, names))
        yield pick(
            f"choose-{i}",
            ["Down"] * rng.randrange(len(names)) + ["Enter"],
            "ctx.ui.pick({" + values + '},{title="Pick item"})',
            visible=(names[0],),
        )
        yield yes(
            f"check-{i}",
            [rng.choice(["h", "k", "Tab", "j", "l"]) for _ in range(1 + i % 4)] + ["Enter"],
        )
