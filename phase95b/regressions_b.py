"""Additional cases found by the two readers after freezing the public inputs."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference import observe, PROFILES, compare, fixed, WORK
from verify_b import record, verify, host
from cases_b import case, edit


def examples():
    yield case("origin", "return tostring(ctx.editor.info().vx)")
    yield case(
        "origin-after", "ctx.editor.set_cursor_position(2,0);return tostring(ctx.editor.info().vx)"
    )
    for i, txt in enumerate(["لا", "لا\\t", "a👋b", "👩‍🚀", "é"]):
        yield case(f"width-{i}", f'return tostring(ctx.editor.text_width("{txt}").width)')
    for i, sep in enumerate(["\u2028", "\u2029", "\u0085", "\r\n", "\r", "\n"]):
        yield case(
            f"separator-{i}",
            "return tostring(#ctx.editor.viewport().rows[1].text)",
            {"a.md": "a" + sep + "b"},
        )
    for name, y, jump in [("visible", 21, "false"), ("jump", 21, "true"), ("beyond", 23, "false")]:
        yield case(
            "scroll-" + name,
            f"""ctx.editor.set_cursor_position(0,{y},{jump})
local i=ctx.editor.info()
return i.vtop.." "..i.cy.." "..ctx.editor.viewport().vtop""",
            {"a.md": "abc\n" * 32},
        )
    yield case(
        "immediate",
        """local v="pending"
local id=ctx.editor.info(function(a) v=tostring(a.cx) end)
return type(id).." "..v""",
    )
    yield case(
        "read",
        """local v="pending"
ctx.editor.info(function(a) v=tostring(a.cx) end)
ctx.editor.cursor()
return v""",
    )
    yield case(
        "matching-id",
        """local v="pending"
local id
id=ctx.editor.info(function(a,x) v=type(x).." "..tostring(x==id and a.request_id==x) end)
ctx.editor.cursor()
return v""",
    )
    yield case(
        "failed-lookup",
        '''local id
id=ctx.documents.snapshot("missing",function(a,x)
 if a.ok==false and type(x)=="number" and id==x then ctx.buffers.open(2) end
end)
return "ok"''',
    )
    yield case(
        "captures-before-resuming",
        """ctx.editor.info(function() ctx.buffers.open(2) end)
local a=ctx.buffers.list()
local b=ctx.buffers.list()
return a[1].id.." "..b[1].id""",
    )
    yield case(
        "nested",
        """local v="pending"
ctx.editor.info(function()
    v="entered"
    ctx.editor.cursor()
    v="ran"
end)
ctx.editor.cursor()
local t=v
ctx.editor.cursor()
return t.." "..v""",
    )
    yield case(
        "callback-edit",
        """ctx.editor.info(function() ctx.buffers.open(2) end)
ctx.editor.cursor()
local p={line=0,character=0}
ctx.documents.apply{expected_revision=0,edits={{range={start=p,["end"]=p},expected_text="",text="!"}}}
local a=ctx.documents.snapshot("a.md").document
local b=ctx.documents.snapshot("sub/b.rs").document
return a.text:sub(1,1).." "..b.text:sub(1,1)""",
    )
    yield case(
        "callback-history",
        """local v="pending"
ctx.documents.history("workspace",function(h) v=tostring(h.total) end)
ctx.editor.cursor()
return v""",
    )
    yield case(
        "callback-cursor",
        """ctx.editor.info(function()ctx.editor.set_cursor_position(1,0)end)
ctx.editor.cursor()
return tostring(ctx.editor.cursor().x)""",
    )
    yield case(
        "stored-column",
        """ctx.editor.set_cursor_position(2,0)
local a=ctx.buffers.list()[1]
return a.column.." "..ctx.editor.display_column().column.." "..ctx.editor.cursor().x""",
    )
    yield case(
        "branch",
        edit()
        + edit()
        + """ctx.documents.undo{transaction_id=action.transaction_id}
"""
        + edit()
        + """local a=ctx.documents.history().entries
return a[1].index.." "..#a[1].children.." "..a[1].children[1].." "..a[1].children[2].." "..a[3].parent.." "..tostring(a[3].current)""",
    )
    yield case(
        "undone",
        edit() + """ctx.documents.undo{transaction_id=action.transaction_id}
local a=ctx.documents.history("workspace").entries[1]
return tostring(a.current).." "..tostring(a.applied).." "..a.buffer_id""",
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
