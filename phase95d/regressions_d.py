"""Compare additional dialog journeys against both Rust CLI profiles."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_d import case, screen, field, pick, yes, CONFIRM, INPUT, PICK, DETAIL, jump
from reference_d import PROFILES, observe
from verify_d import WORK, compare, fixed, host, record, verify

ROWS = """local items={{id="a",label="Apple"},{id="b",label="Berry"}}
local function show(v) report(red.json.encode(v)) end
"""
HANDLERS = "{selected=show,cancelled=show}"


def examples():
    yield jump("upstream-retype", ["z", "Enter", "Backspace", "s", "n", "Enter"])
    yield pick(
        "explicit-parent-match",
        ["z", "Enter"],
        'ctx.ui.pick({"alpha/first.rs","zoo/snow.lua"})',
        "Choose",
        ("alpha/first.rs", "zoo/snow.lua"),
    )
    yield jump("upstream-reset", ["Down", "Up", "Enter"])
    yield pick("default-title", ["Enter"], 'ctx.ui.pick({"Alpha","Beta"})', "Choose")
    yield pick("empty-picker", ["Enter", "Escape"], "ctx.ui.pick({})", "Choose", ())
    yield pick("accent", ["é", "Enter"], 'ctx.ui.pick({"Sky","Café"})', "Choose", ("Sky", "Café"))
    yield pick("emoji", ["🙂", "Enter"], 'ctx.ui.pick({"Sky","🙂"})', "Choose", ("Sky", "🙂"))
    for name, update, keys in [
        ("preselect", 'p:select("b")', ["Enter"]),
        ("preselect-back", 'p:select("b")', ["Up", "Enter"]),
        ("status", 'p:status("Ready")', ["Down", "Enter"]),
        ("replace-rows", 'p:items({{id="c",label="Cyan",data={tag=3}}})', ["Enter"]),
    ]:
        yield case(
            name,
            ROWS + """local p=ctx.ui.picker{title="Choice",items=items,
selected=show,cancelled=show}
""" + update,
            screen("Choice", keys),
        )
    for name, options, keys in [
        ("initial-query", '{initial_query="rr"}', ["Enter"]),
        ("initial-selection", '{initial_selection="b"}', ["Enter"]),
        ("query-backspace", '{initial_query="r"}', ["Backspace", "Enter"]),
        ("callback-cancel", "{}", ["Escape"]),
    ]:
        yield case(
            name,
            ROWS + 'ctx.ui.open_picker("Choose",items,' + options + "," + HANDLERS + ")",
            screen("Choose", keys),
        )
    yield case(
        "copy-row",
        DETAIL + """ctx.ui.open_picker("Choose",items,{},{selected=selected,cancelled=cancelled})
items[1].data.rank=123""",
        screen("Choose", ["Enter"], "Same"),
    )
    yield field("input-empty", ["Enter"], 'ctx.ui.input{title="Field"}')
    yield field("input-trim", ["　", "x", "　", "Enter"])
    yield field("input-tab", ["Tab", "Enter"])
    yield field("input-unicode-initial", ["Enter"], 'ctx.ui.input{title="Field",initial="λ雪"}')
    yield field("input-backspace", ["Backspace", "x", "Enter"])
    yield yes("confirm-up", ["Up", "Enter"])
    yield yes("confirm-right", ["h", "l", "Enter"])
    yield yes("confirm-unknown", ["x", "Enter"])
    for key in ["y", "Escape"]:
        yield case(
            "confirm-" + key,
            ROWS
            + 'ctx.ui.open_confirm("Title","Message",'
            + HANDLERS
            + ',{accept_label="Sure",cancel_label="Skip"})',
            screen("Title", [key], "Sure", "Skip"),
        )
    yield case(
        "input-cancel",
        ROWS + 'ctx.ui.open_input("Field","old",{submitted=show,cancelled=show})',
        screen("Field", ["Backspace", "Enter"], "old"),
    )
    yield case(
        "composer-retry",
        'ctx.ui.open_composer("Draft","",red.array(),{submitted=report})',
        screen("Draft", ["Enter", "o", "k", "Enter"]),
    )
    yield case(
        "composer-resume",
        'ctx.ui.open_composer("Draft","hello",red.array(),{submitted=report})',
        screen("Draft", ["Escape", "Enter"], "hello"),
    )
    yield case(
        "cancel-then-retry",
        f"""local a={INPUT}
local b={CONFIRM}
if a==nil and b then report("retried") end""",
        screen("Field", ["Escape"]),
        screen("Proceed", ["y"]),
    )

    yield field("cancel-input-arity", ["Escape"], f'select("#",{INPUT})')
    yield pick("cancel-picker-arity", ["Escape"], f'select("#",{PICK})')
    first = """local seen=""
local function record(s) seen=seen..s;report(seen) end
ctx.ui.open_input("First","one",{
  submitted=function()record("First") end,cancelled=function()record("Cancelled") end})
"""
    yield case(
        "replace-input",
        first + """ctx.ui.open_input("Second","two",{
        submitted=function()record("Second")end,cancelled=function()record("Closed")end})""",
        screen("Second", ["Enter"], "two"),
    )
    yield case(
        "replace-blocking",
        first + 'record(ctx.ui.input{title="Second",initial="two"} or "none")',
        screen("Second", ["Enter"], "two"),
    )
    yield case(
        "replace-other-kind",
        first + "record(tostring(" + CONFIRM + "))",
        screen("Proceed", ["y"], "Make change?"),
    )
    for name, row in [
        ("path-data", '{id="b",label="Banana",data={search_path="zoo/Banana"}}'),
        ("path-id", '{id="zoo/Banana",label="Banana",kind="FilePath"}'),
    ]:
        yield case(
            name,
            'ctx.ui.open_picker("Choice",{{id="a",label="Apple"},'
            + row
            + "},{},{selected=function(v)report(v.id)end})",
            screen("Choice", ["z", "Enter"], "Apple", "Banana"),
        )
    yield case(
        "two-columns",
        """ctx.ui.open_picker("Choice",{{id="a",label="Apple",annotation="Fruit",detail="Delicious"}},{},{selected=function(v)report(v.label)end})""",
        screen("Choice", ["Enter"], "Apple", "Fruit", "Delicious"),
    )
    yield case(
        "empty-id",
        """ctx.ui.open_picker("Choice",{{id="a",label="Apple"},{id="",label="Berry"}},{initial_selection=""},{selected=function(v)report(v.label)end})""",
        screen("Choice", ["Enter"], "Apple", "Berry"),
    )
    yield pick(
        "smart-case", ["A", "Enter", "Escape"], 'ctx.ui.pick({"apple"})', "Choose", ("apple",)
    )
    yield case(
        "composer-up",
        r"""ctx.ui.open_composer("Draft","ab\ncd",red.array(),{submitted=function(v) report(red.json.encode(v))end})""",
        screen("Draft", ["Up", "x", "Enter"], "ab", "cd"),
    )
    yield case(
        "composer-reinsert",
        """ctx.ui.open_composer("Draft","ab",red.array(),{submitted=report})""",
        screen("Draft", ["Escape", "i", "x", "Enter"], "ab"),
    )
    yield pick(
        "smart-case-row",
        ["A", "Enter"],
        'ctx.ui.pick({"apple","Apple"})',
        "Choose",
        ("apple", "Apple"),
    )
    yield case(
        "composer-tab",
        """ctx.ui.open_composer("Draft","ab",red.array(),{submitted=function(v)report(red.json.encode(v))end})""",
        screen("Draft", ["Tab", "x", "Enter"], "ab"),
    )
    prefix = """local s=""
local function add(v) s=s..v;report(s) end
"""
    read = 'ctx.config.read("theme",function()add("C")end)\n'
    modal = 'ctx.ui.open_input("First","a",{submitted=function()add("F")end})\n'
    for name, body in [
        ("dialog-before-read", modal + read),
        ("read-before-dialog", read + modal),
        ("read-before-block", read + 'add(ctx.ui.input{title="First",initial="F"})'),
    ]:
        yield case(name, prefix + body, screen("First", ["Enter"]))
    yield case(
        "callback-replacement",
        prefix + modal + """ctx.config.read("theme",function()
    ctx.ui.open_input("Second","two",{submitted=function()add("S")end})
end)""",
        screen("Second", ["Enter"], "two"),
    )


def main():
    fixed()
    receipt = "verified.json" if "--scored" in sys.argv else "public.json"
    info = json.loads((WORK / receipt).read_bytes())
    verify(info)
    cases = list(examples())
    refs = [[observe(profile, c) for c in cases] for profile in PROFILES]
    compare(*refs)
    reports = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            actual = list(
                pool.map(lambda c: record(host.program(mode), host.worker(mode), c), cases)
            )
        compare(refs[0], actual)
        reports[mode] = [c["name"] for c in cases]
        print(mode, len(actual), "review journeys matched", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
