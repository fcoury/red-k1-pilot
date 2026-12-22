"""Review reproductions using native terminals, including the original Red TUI."""

import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_g import PLUGINS
from reference_g import red, PROFILES
from live_g import FILES
from verify_g import (
    WORK,
    host,
    fixed,
    verify,
    require,
    launch,
    start,
    command,
    keys,
    end,
    expect,
    wait,
    rows,
    showing,
    dismissed,
)

BURSTS = {
    "delete": (["F4", "x"], "x"),
    "insert": (["F4", "i", "x"], "ix"),
    "empty-query": (["Down", "BSpace", "Enter"], None),
    "no-match": (["z", "F4", "BSpace"], ""),
}
CALLBACKS = {
    "only": 'action=function() p:close() ctx.ui.message("used") end',
    "copy": 'action=function(e) fired=true e.item.data.msg="altered" end, selected=function(i) ctx.ui.message(tostring(fired).." "..i.data.msg) end',
    "empty": "selected=function(i) ctx.ui.message(i.data.msg) end",
    "map": "action=function()end,selected=function()end",
}


def script(name):
    if name in BURSTS:
        return (PLUGINS / "buffer_picker.lua").read_text()
    binding = '{action="try",key="Ctrl-s",label="Apply"}'
    actions = {"map": binding, "empty": "red.array()"}.get(name, "{" + binding + "}")
    return """local red=require("red")
red.command{name="Probe",title="Probe",run=function(ctx)
  local fired,p=false,nil
  p=ctx.ui.picker{title="Probe",items={{id="row",label="one",data={msg="original"}}},
    options={actions=%s},%s}
end}""" % (actions, CALLBACKS[name])


def burst(run, name):
    command(run, "BufferPicker")
    wait(run, lambda s: showing(s, "Buffers") and sum("first sample" in r for r in s) == 2)
    seq, query = BURSTS[name]
    # Submit in one tmux invocation. Waiting for the worker in between
    # keys would hide edits made while the modal loses focus.
    run("send-keys", "-t", "pilot", *seq)
    if query is not None:

        def updated(s):
            if not showing(s, "Buffers"):
                return False
            if not query:
                return (
                    any("Search open buffers" in r for r in s)
                    and sum("first sample" in r for r in s) == 1
                )
            return any(r.split("│", 1)[-1].strip(" │") in ("› " + query, "/ " + query) for r in s)

        wait(run, updated)
        keys(run, ["Escape"])
    dismissed(run)
    state = wait(run, lambda s: "NORMAL" in s[-2] and "one.md" in s[-2] and "first sample" in s[0])
    require("[+]" not in state[-2], "unexpected document edit")
    return dict(active="one.md", query=query, first_line="first sample", dirty=False)


def callback(run, name):
    command(run, "Probe")
    if name == "map":
        wait(run, lambda s: "failed" in s[-1].lower() or "stopped" in s[-1].lower())
        return "rejected"
    wait(run, lambda s: showing(s, "Probe"))
    if name != "empty":
        run("send-keys", "-t", "pilot", "C-s")
    if name != "only":
        keys(run, ["Enter"])
    message = {"only": "used", "copy": "true original", "empty": "original"}[name]
    wait(run, lambda s: not showing(s, "Probe") and s[-1].strip() == message)
    return message


def record(name, exe, vm=None):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for file, text in FILES.items():
            (root / file).write_text(text)
        path = root / "red/plugins/trial.lua"
        path.parent.mkdir(parents=True)
        path.write_text(script(name))
        settings = "wrap = false"
        args = []
        if vm:
            args = ["--plugin-host", str(vm), "--grant-workspace", "trial/BufferPicker"]
        else:
            settings += '\n[plugins]\ntrial="trial.lua"'
        with launch(exe, root, [*args, *FILES], settings=settings) as run:
            start(run)
            if vm:
                expect(run, "plugin-load red/plugins/trial.lua", "Loaded trial")
            result = burst(run, name) if name in BURSTS else callback(run, name)
            if name == "map" and vm is None:
                # Red appends an attention indicator to the command line
                # after rejecting the malformed plugin.
                run("send-keys", "-t", "pilot", ":qa!", "Enter")
                deadline = time.monotonic() + 5
                while (
                    run(
                        "display-message", "-p", "-t", "pilot", "#{pane_dead} #{pane_dead_status}"
                    ).strip()
                    != "1 0"
                ):
                    require(time.monotonic() < deadline, "original editor did not exit cleanly")
                    time.sleep(0.015)
            else:
                end(run)
        require(
            all((root / f).read_bytes() == v.encode() for f, v in FILES.items()), "file changed"
        )
        return result


def cases(exe, vm=None):
    return {n: record(n, exe, vm) for n in [*BURSTS, *CALLBACKS]}


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    reference = [cases(red(m)) for m in PROFILES]
    require(reference[0] == reference[1], "Rust discrepancy")
    results = {}
    for mode in host.MODES:
        results[mode] = cases(host.program(mode), host.worker(mode))
        require(results[mode] == reference[0], mode + " review mismatch")
        print(mode, len(results[mode]), "review cases passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
