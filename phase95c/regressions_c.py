"""Replay independent review findings against both Red CLI profiles and each K1 build."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_c import BASE, package
from reference_c import PROFILES, observe
from verify_c import WORK, compare, fixed, host, record, verify


def examples():
    def probe(name, body):
        return package(name, "(function() " + body + " end)()")

    yield probe(
        "records",
        """local u=red.util
local r={a={b="7"}}
assert(u.equal(r,u.copy(r)) and not u.present(red.json.null))
assert(not u.boolean(false,true) and u.text(nil,"ok")=="ok")
return u.integer(u.get(r,"a","b")).."/"..u.kind({session_update="ping"})""",
    )
    yield probe(
        "strings",
        """local u=red.util
local s="雪/β/x"
assert(u.starts_with(s,"雪") and u.ends_with(s,"x") and u.contains(s,"β"))
assert(u.strip_prefix(s,"雪/")=="β/x" and u.strip_suffix(s,"/x")=="雪/β")
return u.char_at(s,2)..u.length(s)..u.split_once(s,"/")[2]..u.rsplit_once(s,"/")[1]""",
    )
    yield probe(
        "lists",
        """local u=red.util
local a=u.without(u.words("a b c"),"b")
local b=u.extend(u.reversed(a),u.split("雪.d","."))
return u.replace(table.concat(u.append(b,"x"),"."),".","/")""",
    )
    yield probe(
        "whitespace",
        """return tostring(red.text.is_whitespace(" ")).."/"..tostring(red.text.is_whitespace("x"))""",
    )
    yield probe(
        "latest",
        """local s="start"
local function watch(name)
    ctx.tasks.latest("key",function()
        ctx.config.read("theme",function()s=s..name end)
    end)
end
watch("old")
watch("new")
ctx.config.get("theme")
return s""",
    )
    yield probe(
        "suspended-task",
        """local s="start"
local function watch(name)
    ctx.config.read("theme",function()
        ctx.tasks.latest("key",function()
            ctx.config.get("theme")
            s=s..name
        end)
    end)
end
watch("old")
watch("new")
ctx.config.get("theme")
ctx.config.get("theme")
return s""",
    )
    for value in ["nil", "false", "red.json.null"]:
        yield probe(
            "store-" + value,
            f"""ctx.storage.set("a","old")
local _,e=ctx.storage.set("a",{value})
return red.json.encode(ctx.storage.get("a")).."/"..type(e)""",
        )
    for key in ["wrap", "tabstop", "shiftwidth", ""]:
        yield package("setting-" + (key or "empty"), f'red.json.encode(ctx.config.read("{key}"))')
    for key, value in [('"theme",', "v.value"), ("", "v.value.theme")]:
        yield probe(
            "callback-" + ("key" if key else "all"),
            f"""local s="pending"
local id=ctx.config.read({key}function(v,n) s={value}.."/"..n end)
ctx.config.get("theme")
return type(id).."/"..s""",
        )
    yield probe(
        "storage-before-setting",
        """local s="pending"
ctx.storage.read("a",function() s="done" end)
ctx.config.get("theme")
return s""",
    )
    yield probe(
        "setting-before-storage",
        """local s="pending"
ctx.config.read("theme",function(v) s=v.value end)
ctx.storage.get("a")
return s""",
    )
    yield package(
        "configuration-queue",
        "s",
        init="""local s="start"
red.configure("theme",function(ctx) ctx.config.get("theme");s=s.."A" end)
red.configure("theme",function(ctx) s=s.."B" end)""",
    )
    yield package(
        "activation-queue",
        "s",
        init="""local s=""
red.configure("theme",function(ctx) s=s.."C";ctx.config.get("theme");s=s.."G" end)
red.lifecycle("activate",function(ctx)
  s=s.."A"
  ctx.config.read("theme",function(v) s=s.."R" end)
end)""",
    )
    for name, init in [
        ("blocking-init", 'red.config.get("theme")'),
        ("blocking-activate", 'red.lifecycle("activate",function(ctx)ctx.config.get("theme")end)'),
        ("error-config", 'red.configure("theme",function()error("broken")end)'),
        ("error-activate", 'red.lifecycle("activate",function()return nil,{message="stop"}end)'),
    ]:
        yield package(name, init=init, invalid=True)
    for event in ["onEvent:editor:ready", "unknown"]:
        yield package("direct-" + event, manifest_text=BASE + f'[activation]\nevents=["{event}"]\n')
    for value in ["nil", "false", "{}", "red.array()"]:
        yield package(
            "export-" + value,
            "s",
            init=f"""local s="none"
red.lifecycle("state_export",function()return {value} end)
red.lifecycle("state_import",function(_,v)s=type(v)..":"..red.json.encode(v)end)""",
            reload=True,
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
