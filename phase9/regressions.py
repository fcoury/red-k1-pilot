"""Reproduce independent findings without changing the frozen comparisons."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import WORK, PROFILES, observer
from cases import agent, command, event, exposed, hook, load, lua
from check import MODES, verify_builds, fixed, program, worker
from harness import compare, encode, project
from terminal_checks import batch


def examples():
    def tool(body, result="integer", flag="true"):
        return exposed("Foo", body, result).replace("agent=true", "agent=" + flag)

    for name, flag in [("string-flag", '"false"'), ("zero-flag", "0"), ("table-flag", "{}")]:
        yield name, [load("demo", tool("return 7", flag=flag)), agent("Foo")]
    for name in ("Fée", "Send.Note"):
        yield name, [load("demo", lua(name, "hello")), command(name)]
    yield "warning", [
        load("demo", tool('ctx.ui.message("ok"); return nil,{message="oops"}')),
        command("Foo"),
    ]
    yield "typed", [load("demo", tool('ctx.ui.message("ok"); return "bad"')), command("Foo")]
    yield "error", [load("demo", tool('return nil,{message="oops"}', "integer?")), agent("Foo")]
    yield "mixed", [load("demo", tool("return {1,extra=2}", "array")), agent("Foo")]
    src = tool("return args.a", "array").replace("agent=true", 'agent=true,args={a="array"}')
    yield "null", [load("demo", src), agent("Foo", {"a": [None]})]
    yield "absent", [load("demo", tool("ctx.ui.message(type(args)); return 1")), command("Foo")]
    raw = tool('ctx.ui.message(args.name.."|"..args.raw_args.."|"..#args.args); return 1').replace(
        "agent=true", "arguments=true"
    )
    yield "raw", [load("demo", raw), command("Foo a 23")]
    fail = 'require("red").on("file:saved",function()error("broken")end)\n'
    returned = 'require("red").on("file:saved",function()return nil,{message="oops"}end)\n'
    yield "returned", [load("a", returned), load("b", hook("next")), event()]
    yield "repeated", [load("a", fail * 2 + hook("seen")), load("b", hook("next")), event()]
    yield "last", [load("a", hook("first")), load("b", fail), event()]
    yield "middle", [load("a", hook("first") + fail + hook("last")), event()]
    src = "".join(
        f'#[red::on("file:saved")]\nfn failed{i}(event: Json) {{ let x = 1 / 0; }}\n'
        for i in range(2)
    )
    src += '\n#[red::on("file:saved")]\nfn ok(event: Json){red::execute("Print","seen");}'
    yield "husk", [load("a", src, "hk"), load("b", hook("next")), event()]
    yield "rollback", [
        load("a", lua("A", "old")),
        load("b", lua("B", "current")),
        load("a", lua("B", "new")),
        command("A"),
    ]
    yield "subscription-order", [
        load("a", hook("old")),
        load("b", hook("before")),
        load("a", hook("after")),
        event(),
    ]


def rust(profile, example):
    name, steps = example
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        out = subprocess.run(
            [observer(profile)],
            input=encode(steps) + b"\n",
            cwd=d,
            check=True,
            timeout=10,
            capture_output=True,
            env=dict(HOME=d, XDG_CONFIG_HOME=d, PATH="/usr/bin:/bin", TMPDIR=d),
        )
        rows = json.loads(out.stdout)
    # The original driver exports failed owners separately from the action
    # queue. Check both streams, then use the fixture's fixed handler order
    # when a successful callback precedes a failed callback.
    if name in {"last", "middle"}:
        failed = ["b"] if name == "last" else ["a"]
        messages = (
            [["Print", "first"]] if name == "last" else [["Print", "first"], ["Print", "last"]]
        )
        if rows[-1]["failed"] != failed or rows[-1]["effects"] != messages:
            raise ValueError("unexpected Red callback outcome")
        projected = project(steps, rows)
        projected[-1]["notice"] = (
            "first | Failed: b" if name == "last" else "first | Failed: a | last"
        )
        return [name, projected]
    if name in {"mixed", "typed", "error"}:
        why, notice = {
            "typed": ("must return integer", "Invalid result"),
            "error": ("oops", "Plugin command failed"),
            "mixed": ("expected a dense array", "Invalid result"),
        }[name]
        last = rows[-1]
        if why not in last["error"] or last["effects"] != (
            [["Print", "ok"]] if name == "typed" else []
        ):
            raise ValueError("unexpected Red command outcome")
        projected = project(steps[:-1], rows[:-1])
        projected.append(
            dict(
                commands=projected[-1]["commands"],
                notice=("ok | " if name == "typed" else "") + notice,
            )
        )
        return [name, projected]
    return [name, project(steps, rows)]


def run():
    fixed()
    scored = "--scored" in sys.argv
    data = json.loads((WORK / ("verified.json" if scored else "public.json")).read_bytes())
    verify_builds(data)
    cases = list(examples())
    references = [[rust(p, c) for c in cases] for p in PROFILES]
    compare(*references)
    reports = {}
    for mode in MODES:
        rows = batch(program(mode), worker(mode), cases)
        compare(references[0], rows)
        reports[mode] = [k for k, _ in rows]
        print(mode, len(rows), "review journeys passed", flush=True)
    verify_builds(data)
    (WORK / "regressions.json").write_text(json.dumps(reports, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    run()
