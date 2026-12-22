"""Local plugin packages and ordinary public Lua commands for Red host 0.23."""

import json
import random


def manifest(owner="sample", entry="src/main.lua", api="^0.23.0", version="1.0.0"):
    return f"""[plugin]
id = "{owner}"
name = "Sample package"
version = "{version}"
red_api = "{api}"
entry = "{entry}"
"""


BASE = manifest()


def package(
    name, expr='"ready"', *, init="", files=None, manifest_text=BASE, reload=False, invalid=False
):
    source = (
        """local red=require("red")
"""
        + init
        + """
red.command{name="Check",run=function(ctx)
    local function run_probe()
        return """
        + expr
        + """
    end
    local result=tostring(run_probe())
    ctx.ui.message(result)
    return result
end}
"""
    )
    return dict(
        name=name,
        files={"red-plugin.toml": manifest_text, "src/main.lua": source, **(files or {})},
        reload=reload,
        invalid=invalid,
    )


def public():
    yield package("simple")
    yield package("alias", "red.host_version", manifest_text=manifest("other-id"))
    yield package("exact", manifest_text=manifest(api="=0.23.0", version="2.3.4-beta.2"))
    yield package("compatible", manifest_text=manifest(api=">=0.23.0, <0.24.0"))
    yield package("activation", manifest_text=BASE + '\n[activation]\ncommands=["Check"]\n')
    yield package(
        "dotted",
        'words.greet("雪")',
        init='local words=require("lib.words")',
        files={"lib/words.lua": 'return {greet=function(s) return "hi "..s end}'},
    )
    yield package(
        "nested",
        "dep",
        init='local dep=require("outer")',
        files={"outer.lua": 'return "A"..require("m.inner")', "m/inner.lua": 'return "B"'},
    )
    yield package(
        "cache",
        'x==require("counter") and x.total or "bad"',
        init='local x=require("counter");x.total=x.total+1',
        files={"counter.lua": "return {total=3}"},
    )
    yield package(
        "false-module",
        "tostring(x)",
        init='local x=require("off")',
        files={"off.lua": "return false"},
    )
    yield package(
        "state",
        "red.state.count",
        init='red.state.count=0;red.lifecycle("activate",function(ctx)ctx.state.count=ctx.state.count+1 end)',
    )
    yield package(
        "import",
        "s",
        init="""local s=""
red.lifecycle("activate",function() s=s.."A" end)
red.lifecycle("state_export",function() return {name=s} end)
red.lifecycle("state_import",function(_,v) s=s.."I"..v.name end)""",
        reload=True,
    )
    yield package(
        "config-callback",
        "seen",
        init='local seen="?";red.configure("theme",function(ctx,v) seen=v.value end)',
    )
    yield package(
        "config",
        """ctx.config.get("theme").."/"..ctx.config.get("scrolloff").."/"..tostring(ctx.config.get("relative_line_numbers"))""",
    )
    yield package("missing-config", "type(ctx.config.get('unknown'))")
    yield package(
        "store", '(function()ctx.storage.set("a",{n=7});return ctx.storage.get("a").n end)()'
    )
    yield package("empty-store", "type(ctx.storage.get('missing'))")
    yield package("json", """red.json.encode(red.json.decode('[1,null,"snow"]'))""")
    yield package(
        "text",
        """red.text.lower(red.text.trim("   HELLO ")).."|"..red.text.byte_to_char("a👋b",5)""",
    )
    yield package(
        "util", """red.util.slice("β雪hello",0,2).."|"..red.util.kind({type="message"})"""
    )
    yield package("array", """red.json.encode(red.util.append(red.array(),red.json.null))""")
    yield package("latest", """ctx.tasks.latest("x",function() return "fresh" end)""")
    for key, text in [
        ("wrong-schema", "schema_version = 99\n" + BASE),
        ("blank-name", BASE.replace("Sample package", "  ")),
        ("bad-id", manifest("Upper.Name")),
        ("invalid-version", manifest(version="1.2")),
        ("old-api", manifest(api="^0.22.0")),
        ("future-api", manifest(api="^0.24.0")),
        ("wildcard", manifest(api="*")),
        ("unknown", BASE + "typo=true\n"),
        ("missing-entry", manifest(entry="gone.lua")),
        ("escape", manifest(entry="../src/main.lua")),
        ("dangling-command", BASE + '[activation]\ncommands=["Mystery"]\n'),
    ]:
        yield package(key, manifest_text=text, invalid=True)
    for key, init, files in [
        ("missing-module", 'require("missing")', {}),
        ("bad-module", 'require("bad-name")', {}),
        ("nil-module", 'require("empty")', {"empty.lua": "local x=4"}),
        (
            "cycle",
            'require("first")',
            {"first.lua": 'return require("two")', "two.lua": 'return require("first")'},
        ),
        ("bad-hook", 'red.lifecycle("nope",function()end)', {}),
        (
            "duplicate-hook",
            'red.lifecycle("activate",function()end);red.lifecycle("activate",function()end)',
            {},
        ),
        ("activation-error", 'red.lifecycle("activate",function()error("no")end)', {}),
    ]:
        yield package(key, init=init, files=files, invalid=True)


def variants(seed):
    rng = random.Random(seed)
    for i in range(6):
        tag = str(rng.randrange(10000, 99999))
        owner = "pkg_" + tag
        api = rng.choice(["^0.23", "=0.23.0", "~0.23.0"])
        name = "part" + tag
        settings = manifest(owner, api=api)
        yield package(
            f"dep-{i}",
            "x",
            init=f'local x=require("common.{name}")',
            files={f"common/{name}.lua": "return " + json.dumps("v" + tag)},
            manifest_text=settings,
        )
        yield package(
            f"entry-{i}",
            "value",
            init=f"""local value=0
red.lifecycle("activate",function()value={tag} end)
red.lifecycle("state_export",function()return value end)
red.lifecycle("state_import",function(_,previous)value=previous+1 end)""",
            manifest_text=settings,
            reload=True,
        )
        yield package(
            f"bad-{i}",
            manifest_text=manifest(owner, api="^0." + str(rng.randint(24, 99)) + ".0"),
            invalid=True,
        )
        yield package(
            f"storage-{i}",
            f"""(function() ctx.storage.set("{name}","{tag}");return ctx.storage.get("{name}") end)()""",
            manifest_text=settings,
        )
