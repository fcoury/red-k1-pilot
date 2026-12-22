"""Small service scripts, public Red fixture steps and matching disposable OS inputs."""

import json
from pathlib import Path
import random

TEMPLATES = Path(__file__).resolve().parents[1] / "reference/src/plugin/lua/templates"
HEAD = """local red=require("red")
local state=""
local done=false
local function add(value) state=state..tostring(value) end
red.command{name="Report",run=function(ctx)
  local value=done and ("["..state.."]") or "pending"
  ctx.ui.message(value)
  return value
end}
"""
FILES = {"doc.md": "untouched\n"}


def case(name, init, run, steps, **kwargs):
    source = (
        HEAD
        + init
        + '\nred.command{name="Run",run=function(ctx)\n'
        + run
        + '\nctx.ui.message("armed")\nend}\n'
    )
    return dict(name=name, source=source, steps=steps + [dict(command="Report")], **kwargs)


def timed(name, body, handler="", init="", ms=120):
    start = """local next_id
local names={}
local finish
red.on("timeout:callback",function(ctx,e)
    local id=e.timer_id
    if id==finish then done=true;return end
    local token=names[id]
    if token then add(token) end
    """ + handler + "\nend)\n" + init
    return case(
        name,
        start,
        body + f"\nfinish=ctx.time.set_timeout({ms})",
        [dict(advance_ms=delay) for delay in [10, 15, 30, ms]],
    )


def timer(delay, name):
    return f'names[ctx.time.set_timeout({delay})]="{name}"\n'


def stream(name, lines, *, code=0, channel="stdout", direct=False, args=(), newline=True):
    event = """function(host,e)
    if e.process_id~=id or host~=red then add("bad-id") end
    if e.type=="exit" then add("exit"..e.code);done=true
    elseif e.type=="stdout" then add("out"..e.line.."/")
    elseif e.type=="stderr" then add("err"..e.line.."/")
    else add("error") end
end"""
    options = (
        '{command="localtool",args=red.array({' + ",".join(json.dumps(a) for a in args) + "})}"
    )
    if direct:
        body = "id=ctx.process.spawn(" + options + ')\nred.on("process:"..id,' + event + ")"
    else:
        body = "local handle=ctx.process.stream(" + options + "," + event + ")\nid=handle.id"
    events = [dict(type=channel, line=l) for l in lines] + [dict(type="exit", code=code)]
    return case(
        name,
        "local id",
        body,
        [dict(process="localtool", value=e) for e in events],
        tool=dict(lines=lines, code=code, channel=channel, args=list(args), newline=newline),
    )


def query(name, method, expr, response, probe, files, callback=False):
    if callback:
        body = f"""local id
id=ctx.workspace.{expr},function(v,n) add(tostring(id==n).."/");add({probe});done=true end)"""
    else:
        body = f"""local v=ctx.workspace.{expr})
add({probe});done=true"""
    return case(name, "", body, [dict(reply=method, value=response)], defer=[method], files=files)


def listing(name="directory", callback=False):
    response = dict(
        path="src",
        entries=[
            dict(name="lib", kind="directory", path="src/lib"),
            dict(name="Alpha.rs", kind="file", path="src/Alpha.rs"),
            dict(name="z.md", kind="file", path="src/z.md"),
        ],
        truncated=False,
        error=None,
    )
    return query(
        name,
        "ListDirectory",
        'list_directory("src"',
        response,
        'v.path.."/"..#v.entries.."/"..v.entries[1].kind.."/"..v.entries[2].path.."/"..v.entries[3].name',
        {"src/Alpha.rs": "x", "src/z.md": "q", "src/lib/mod.rs": "y"},
        callback,
    )


def content(name="search", text="雪 x hit hit", tag=8, callback=False):
    start = text.encode().index(b"hit")
    index = text.index("hit")
    item = dict(
        label="book.txt",
        kind="FileMatch",
        detail=text,
        annotation=f"sub/:2:{start+1}",
        data=dict(location=dict(line=1, column=start, column_encoding="utf8-byte")),
        detail_matches=[[index, index + 3], [index + 4, index + 7]],
    )
    response = dict(
        generation=tag, preview_enabled=False, total=1, error="", truncated=False, items=[item]
    )
    return query(
        name,
        "SearchWorkspaceContent",
        'search_content({pattern="hit",regex=false,preview=false,generation=' + str(tag) + "}",
        response,
        'v.generation.."/"..v.total.."/"..v.items[1].label.."/"..v.items[1].data.location.line.."/"..v.items[1].data.location.column.."/"..v.items[1].detail_matches[1][1].."/"..v.items[1].detail_matches[2][2]',
        {"sub/book.txt": "title\n" + text + "\n"},
        callback,
    )


def public():
    yield timed("timer", timer(10, "A"))
    yield timed("immediate", timer(0, "zero"))
    yield timed(
        "clock",
        """local t=ctx.time.now()
add(type(t).."/"..tostring(ctx.time.now()>=t))""",
    )
    yield timed(
        "identity",
        '''local a=ctx.time.set_timeout(30)
local b=ctx.time.set_timeout(30)
add(type(a).."/"..tostring(a~=b))
names[a]="A";names[b]="B"''',
    )
    yield timed(
        "cancel",
        """local a=ctx.time.set_timeout(40)
names[a]="bad";ctx.time.cancel_timeout(a);add("ok")""",
    )
    yield timed("same-delay", timer(15, "a") + timer(15, "b") + timer(15, "c"))
    yield timed("different-delay", timer(50, "C") + timer(10, "A") + timer(20, "B"))
    yield timed(
        "nested", timer(10, "A"), 'if token=="A" then names[ctx.time.set_timeout(10)]="B" end'
    )
    yield timed(
        "stop-next",
        '''next_id=ctx.time.set_timeout(50)
names[next_id]="bad"
names[ctx.time.set_timeout(10)]="stop"''',
        'if token=="stop" then ctx.time.cancel_timeout(next_id) end',
        "",
        ms=160,
    )
    yield timed(
        "debounce",
        """ctx.time.debounce("q",35,function()add("old")end)
ctx.time.debounce("q",15,function(h)add(h==ctx and "new" or "wrong")end)""",
    )
    yield timed(
        "two-keys",
        """ctx.time.debounce("a",10,function()add("a")end)
ctx.time.debounce("b",40,function()add("b")end)""",
    )
    yield timed(
        "debounce-again",
        """ctx.time.debounce("a",10,function(c)
 add("a");c.time.debounce("a",10,function()add("b")end)
end)""",
    )
    yield stream("stdout", ["first", "second"])
    yield stream("stderr", ["warning"], channel="stderr", code=3)
    yield stream("nonzero", [], code=7)
    yield stream("tail", ["open"], newline=False)
    yield stream("direct", ["line"], direct=True)
    yield stream("blank", ["a", "", "b"])
    yield stream("utf8", ["雪", "β"])
    yield stream("argv", ["literal"], args=["two words", "$name", "a;b"])
    yield listing()
    yield listing("directory-callback", True)
    yield content()
    yield content("search-callback", callback=True)


def variants(seed):
    rng = random.Random(seed)
    for i in range(6):
        tag = str(rng.randrange(100, 999))
        yield timed(f"timer-{i}", timer(10, tag) + timer(45, "end"))
        yield timed(
            f"replace-{i}",
            'ctx.time.debounce("k",40,function()add("old")end)\nctx.time.debounce("k",20,function()add("'
            + tag
            + '")end)',
        )
        yield stream(f"job-{i}", [tag, "ok"], code=i, direct=i % 2 == 0, newline=i % 3 != 0)
        yield content(
            f"search-{i}", "雪" * rng.randrange(1, 6) + " " + tag + " hit hit", int(tag), i % 2 == 1
        )
