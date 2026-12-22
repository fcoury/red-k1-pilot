"""Check both visible dialogs and their consequences using the production editor."""

from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_d import (
    ROOT,
    WORK,
    HERE,
    FILES,
    host,
    verify,
    fixed,
    launch,
    start,
    keys,
    command,
    send,
    wait,
    end,
    expect,
    invoke,
    rows,
    showing,
    dismissed,
    require,
)
from reference_d import fixture, PROFILES, TEMPLATE

EXAMPLES = ROOT / "examples/dialogs"
PRELUDE = 'local red=require("red")\n'
PROMPT = 'ctx.ui.input{title="Field",initial="sample"}'


def script(body, name="Go"):
    return PRELUDE + 'red.command{name="' + name + '",run=function(ctx) ' + body + " end}\n"


def args(vm, *extra):
    return ["--plugin-host", str(vm), *extra, *FILES]


def load(exe, vm, root, body, *grants, settings="wrap = false"):
    (root / "local.lua").write_text(body)
    return launch(exe, root, args(vm, "--plugin", "local.lua", *grants), settings)


def show(run, cmd, title):
    command(run, cmd)
    return wait(run, lambda s: showing(s, title))


def ready(run):
    start(run)
    wait(run, lambda s: "Loaded local" in s[-1])


def result(run, value):
    return wait(run, lambda s: s[-1].strip() == value and not any("┌" in l for l in s[:-2]))


def example(exe, vm, root):
    notes = (EXAMPLES / "notes.lua").read_text()
    picker = (EXAMPLES / "picker.lua").read_text()
    require(picker == TEMPLATE.read_text(), "upstream template changed")
    for mode in PROFILES:
        for key, text, revision in [("y", "Question: ok\nfirst\n", 1), ("Enter", "first\n", 0)]:
            state = fixture(
                mode,
                dict(name="notes", source=notes, command="InsertNote"),
                [dict(key=k) for k in ["Down", "Enter", "o", "k", "Enter", key]],
            )
            require(
                state["text"] == text and state["revision"] == revision and not state["dialog"],
                "reference notes",
            )
    (root / "picker.lua").write_text(picker)
    with load(
        exe,
        vm,
        root,
        notes,
        "--grant-documents",
        "local/InsertNote",
        "--grant-workspace",
        "picker/JumpBuffer",
    ) as run:
        ready(run)
        for key in ["Enter", "y"]:
            show(run, "InsertNote", "Note type")
            keys(run, ["Down", "Enter"])
            wait(run, lambda s: showing(s, "Note text"))
            send(run, "ok")
            keys(run, ["Enter"])
            wait(run, lambda s: showing(s, "Insert at the top?") and "Question: ok" in "".join(s))
            keys(run, [key])
            if key == "Enter":
                state = result(run, "Note cancelled")
                require("first" in state[0] and "[+]" not in state[-2], "default edited")
            else:
                state = result(run, "Note inserted")
                require(
                    "Question: ok" in state[0] and "first" in state[1] and "[+]" in state[-2],
                    "wrong edit",
                )
        send(run, "u")
        wait(run, lambda s: "first" in s[0] and "[+]" not in s[-2])
        show(run, "Compose", "Draft")
        send(run, "idea")
        keys(run, ["Enter"])
        result(run, "Submitted idea")
        expect(run, "plugin-load picker.lua", "Loaded picker")
        show(run, "JumpBuffer", "Buffers")
        keys(run, ["s", "n", "Enter"])
        wait(run, lambda s: "snow.lua" in s[-2] and "雪" in s[0] and not showing(s, "Buffers"))
        end(run)


def no_grant(exe, vm, root):
    with load(
        exe,
        vm,
        root,
        script(f"""local text={PROMPT}
local data,err=ctx.documents.snapshot()
ctx.ui.message(text.."/"..err.message)"""),
    ) as run:
        ready(run)
        show(run, "Go", "Field")
        keys(run, ["x", "Enter"])
        result(run, "x/Document access denied")
        end(run)


def original_row(exe, vm, root):
    body = """local item=ctx.ui.pick({{label="North",n=2},{label="South",n=3},{label="East",n=4}},{title="Direction"})
ctx.ui.message("answer "..item.n)"""
    with load(exe, vm, root, script(body)) as run:
        ready(run)
        show(run, "Go", "Direction")
        keys(run, ["Down"])
        wait(run, lambda s: any("›" in l and "South" in l for l in s))
        send(run, "ea")
        wait(run, lambda s: any("›" in l and "East" in l for l in s) and "South" not in "".join(s))
        keys(run, ["Enter"])
        result(run, "answer 4")
        end(run)


def waiting(exe, vm, root):
    with load(exe, vm, root, script(f'ctx.ui.message("input "..{PROMPT})')) as run:
        ready(run)
        show(run, "Go", "Field")
        time.sleep(3.25)
        require(showing(rows(run), "Field"), "human delay counted as guest timeout")
        keys(run, ["Enter"])
        result(run, "input sample")
        end(run)


def restore(exe, vm, root):
    # Cancellation returns zero Lua results. Assignment converts that to
    # one nil. Passing it straight to tostring instead raises a guest error.
    body = f'local value={PROMPT};ctx.ui.message("result "..tostring(value))'
    source = script(body) + script(f'ctx.ui.message("result "..tostring({PROMPT}))', "Direct")
    with load(exe, vm, root, source) as run:
        ready(run)
        send(run, "iX<Esc>")
        wait(run, lambda s: "Xfirst" in s[0] and "[+]" in s[-2])
        show(run, "Go", "Field")
        send(run, ":wq")
        wait(run, lambda s: ":wq" in "".join(s[:-2]))
        keys(run, ["Escape"])
        state = result(run, "result nil")
        require("Xfirst" in state[0] and "[+]" in state[-2], "dirty buffer lost")
        show(run, "Direct", "Field")
        keys(run, ["Escape"])
        state = result(run, "Plugin command failed")
        require("Xfirst" in state[0] and "[+]" in state[-2], "error changed dirty buffer")
        send(run, "u")
        wait(run, lambda s: "first" in s[0] and "[+]" not in s[-2])
        expect(run, "plugin-reload local", "Loaded local")
        show(run, "Go", "Field")
        keys(run, ["Enter"])
        result(run, "result sample")
        expect(run, "plugin-unload local", "Unloaded local")
        expect(run, "plugins", "No plugin commands")
        end(run)


def resize(exe, vm, root):
    with load(
        exe,
        vm,
        root,
        script(f'ctx.ui.message("typed "..{PROMPT})'),
        settings='theme="red-light.json"',
    ) as run:
        ready(run)
        show(run, "Go", "Field")
        send(run, "a雪")
        wait(run, lambda s: "a雪" in "".join(s))
        for w, h in [(48, 10), (105, 32), (80, 24)]:
            run("resize-window", "-t", "pilot", "-x", str(w), "-y", str(h))
            wait(run, lambda s: len(s) == h and showing(s, "Field") and "a雪" in "".join(s))
        keys(run, ["Enter"])
        result(run, "typed a雪")
        end(run)


def paste(exe, vm, root):
    with load(exe, vm, root, script(f'ctx.ui.message("value "..{PROMPT})')) as run:
        ready(run)
        show(run, "Go", "Field")
        run("set-buffer", "雪:wq")
        run("paste-buffer", "-p", "-t", "pilot")
        wait(run, lambda s: "雪:wq" in "".join(s[:-2]))
        keys(run, ["Enter"])
        state = result(run, "value 雪:wq")
        require("[+]" not in state[-2] and "first" in state[0], "paste escaped prompt")
        end(run)


def callback(exe, vm, root):
    body = """local row={id="x",label="One",data={n=7}}
local h=ctx.ui.picker{title="Choose",items={row,{id="y",label="Two"}},
  selected=function(v)ctx.ui.message(v.id.."/"..v.data.n)end}
h:status("2 options")
row.data.n=100
"""
    with load(exe, vm, root, script(body)) as run:
        ready(run)
        state = show(run, "Go", "Choose")
        require("2 options" in "".join(state), "missing status")
        keys(run, ["Enter"])
        result(run, "x/7")
        end(run)


def history(exe, vm, root):
    body = """ctx.ui.open_composer("Compose","draft",{"newer","older"},{
        submitted=function(v)ctx.ui.message("sent "..v)end,
        cancelled=function()ctx.ui.message("closed")end})"""
    with load(exe, vm, root, script(body)) as run:
        ready(run)
        show(run, "Go", "Compose")
        keys(run, ["Left"])
        for k, value in [("C-p", "newer"), ("C-p", "older"), ("C-n", "newer"), ("C-n", "draft")]:
            keys(run, [k])
            wait(run, lambda s: value in "".join(s[:-2]))
        keys(run, ["X", "Enter"])
        result(run, "sent drafXt")
        show(run, "Go", "Compose")
        keys(run, ["Escape"])
        wait(run, lambda s: showing(s, "Compose") and "NORMAL" in "".join(s[:-2]))
        keys(run, ["Escape"])
        result(run, "closed")
        end(run)


def scrolling(exe, vm, root):
    body = """local entries=red.array()
for i=1,40 do entries[i]="Choice "..i end
ctx.ui.message("Picked "..ctx.ui.pick(entries,{title="Scroll"}))"""
    with load(exe, vm, root, script(body)) as run:
        ready(run)
        show(run, "Go", "Scroll")
        run("send-keys", "-t", "pilot", "-N", "21", "Down")
        wait(run, lambda s: any("›" in l and "Choice 22" in l for l in s))
        keys(run, ["Enter"])
        result(run, "Picked Choice 22")
        end(run)


def confirm_choice(exe, vm, root):
    body = """local answer=ctx.ui.confirm{title="Review",message=string.rep("word ",100)}
ctx.ui.message(tostring(answer))"""
    with load(exe, vm, root, script(body)) as run:
        ready(run)
        show(run, "Go", "Review")
        wait(run, lambda s: "› Cancel" in "".join(s) and "..." in "".join(s[:-2]))
        keys(run, ["Left"])
        wait(run, lambda s: "› Accept" in "".join(s))
        keys(run, ["Enter"])
        result(run, "true")
        end(run)


def faulty(exe, vm, root, name):
    probe = root / "probe"
    probe.write_text(f"#!{sys.executable} -B\n" + (HERE / "probe_d.py").read_text())
    probe.chmod(0o700)
    (root / (name + ".lua")).write_text("-- local probe")
    with launch(exe, root, args(probe)) as run:
        start(run)
        expect(run, "plugin-load " + name + ".lua", "Loaded " + name)
        if name == "Mismatch":
            expect(run, "plugin " + name, "Plugin command failed")
        else:
            show(run, "plugin " + name, name)
            if name == "Stall":
                keys(run, ["x", "Enter"])
            else:
                (root / "release").touch()
            result(run, "Plugin command failed")
        expect(run, "plugins", "No plugin commands")
        end(run)
    require((root / "answer").exists() == (name == "Stall"), "answer sent after worker failure")


CHECKS = [
    example,
    no_grant,
    original_row,
    waiting,
    restore,
    resize,
    paste,
    callback,
    history,
    scrolling,
    confirm_choice,
]
FAULTS = ["Mismatch", "Early", "Partial", "Closed", "Stall"]


def check(fn, exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for p, text in FILES.items():
            (root / p).write_text(text)
        if isinstance(fn, str):
            faulty(exe, vm, root, fn)
        else:
            fn(exe, vm, root)
        require(
            all((root / p).read_bytes() == text.encode() for p, text in FILES.items()),
            "unexpected save",
        )


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    report = {}
    for mode in host.MODES:
        checks = []
        for fn in [*CHECKS, *FAULTS]:
            check(fn, host.program(mode), host.worker(mode))
            checks.append(fn if isinstance(fn, str) else fn.__name__)
        print(mode, len(checks), "real terminal checks passed", flush=True)
        report[mode] = checks
    verify(info)
    (WORK / "live.json").write_text(json.dumps(report, indent=2) + "\n")
