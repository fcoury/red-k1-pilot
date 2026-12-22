"""Local Red API 0.23.0 inputs. No plugin discovery, services or user state."""

import json
import random
from build import REF


def load(owner, source, language="lua"):
    return dict(op="load", owner=owner, path=f"{owner}.{language}", source=source)


def command(text):
    return dict(op="command", input=text)


def agent(name, args=None, granted=True, dirty=False, owner="demo"):
    return dict(
        op="agent",
        owner=owner,
        name=name,
        args=args or {},
        grants=[owner + "/" + name] if granted else [],
        info={"buffers": [{"id": 1, "dirty": dirty}, {"id": 2, "dirty": False}]},
    )


def event(name="file:saved"):
    payload = dict(file="a.txt", document_id=1, buffer_index=0) if name == "file:saved" else {}
    return dict(op="event", name=name, payload=payload)


def template(name):
    return (REF / "src/plugin/lua/templates" / (name + ".lua")).read_text()


def lua(name, message):
    return f"""local red = require("red")
red.command {{ name="{name}", run=function(ctx) ctx.ui.message({json.dumps(message,ensure_ascii=False)}) end }}
"""


def husk(name, message):
    return f"""#[red::command(name = "{name}", title = "Print a message")]
fn greet() {{ red::execute("Print", {json.dumps(message,ensure_ascii=False)}); }}
"""


def hook(label, name="file:saved"):
    return f'local red = require("red")\nred.on("{name}",function(ctx,event) ctx.ui.message("{label}") end)\n'


def exposed(name, expr, result="integer"):
    return f"""local red = require("red")
red.command {{ name="{name}",agent=true,result="{result}",run=function(ctx,args) {expr} end }}
"""


def public():
    hello = load("demo", template("command"))
    count = load("demo", template("agent"))
    yield "hello", [hello, command("SayHello"), command("SayHello name=Felipe")]
    yield "unknown-argument", [hello, command("SayHello who=reader")]
    yield "duplicate-argument", [hello, command("SayHello name=a name=b")]
    yield "husk", [load("husk", husk("Spark", "Hello from Husk"), "hk"), command("Spark")]
    yield "mixed", [
        hello,
        load("other", husk("Alpha", "Husk"), "hk"),
        command("Alpha"),
        command("SayHello"),
    ]
    yield "collision", [hello, load("other", lua("SayHello", "bad")), command("SayHello")]
    yield "reload", [hello, load("demo", lua("Greet", "new")), command("Greet")]
    yield "failed-reload", [hello, load("demo", "local ="), command("SayHello")]
    yield "unload", [hello, dict(op="unload", owner="demo"), command("SayHello")]
    yield "ordered", [load("a", hook("one") + hook("two")), load("b", hook("three")), event()]
    yield "husk-hook", [
        load(
            "watch",
            '#[red::on("file:saved")]\nfn saved(event: Json) { red::execute("Print", "saved"); }',
            "hk",
        ),
        event(),
    ]
    yield "isolate", [
        load("a", 'local red=require("red")\nred.on("file:saved",function() error("broken") end)'),
        load("b", hook("still here")),
        event(),
    ]
    yield "changed", [load("a", hook("edit", "buffer:changed")), event("buffer:changed")]
    yield "state", [
        load(
            "demo",
            """local red=require("red")
local n=0
red.command { name="Tick",run=function(ctx) n=n+1; ctx.ui.message("tick "..n) end }""",
        ),
        command("Tick"),
        command("Tick"),
    ]
    yield "denied", [count, agent("CountBuffers", granted=False)]
    yield "granted", [count, agent("CountBuffers"), agent("CountBuffers", {"dirty": True})]
    yield "dirty", [count, agent("CountBuffers", {"dirty": True}, dirty=True)]
    yield "wrong-argument", [count, agent("CountBuffers", {"dirty": "wrong"})]
    yield "not-agent", [hello, agent("SayHello")]
    yield "read-only", [
        load("demo", exposed("TryWrite", 'ctx.ui.message("denied"); return 1')),
        agent("TryWrite"),
    ]
    yield "wrong-result", [load("demo", exposed("Bad", 'return "text"')), agent("Bad")]
    yield "fresh", [
        load("demo", "local n=0\n" + exposed("Step", "n=n+1; return n")),
        agent("Step"),
        agent("Step"),
    ]
    yield "no-result", [
        load(
            "demo",
            'local red=require("red")\nred.command {name="Bad",agent=true,run=function()end}',
        )
    ]
    yield "failed-command", [
        load(
            "a",
            'local red=require("red")\nred.command {name="Bad",run=function() error("broken") end}',
        ),
        load("b", lua("Good", "fine")),
        command("Bad"),
        command("Good"),
    ]


def variants(seed):
    rng = random.Random(seed)
    for i in range(4):
        name = f"Act{rng.randrange(10000)}"
        owner = f"p{rng.randrange(10000)}"
        word = rng.choice(["雪", "red", "K1", "λ"]) + str(rng.randrange(1000))
        other = str(rng.randrange(10000))
        for lang, factory in [("hk", husk), ("lua", lua)]:
            yield f"{lang}-{i}", [
                load(owner, factory(name, word), lang),
                command(name),
                load(owner, factory(name, other), lang),
                command(name),
            ]
        yield f"call-{i}", [
            load(owner, exposed(name, "return " + other)),
            agent(name, owner=owner, granted=bool(i % 2)),
        ]
        yield f"order-{i}", [load("alpha", hook(word)), load(owner, hook(other)), event()]
        yield f"edit-{i}", [
            load(owner, template("agent")),
            agent("CountBuffers", {"dirty": bool(i % 2)}, dirty=bool(i // 2), owner=owner),
        ]
