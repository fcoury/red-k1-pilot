"""Focused restore refusals using the existing project worker, relay and panel helpers."""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from restore_panel import WORK, ROOT, NAME, GRANT, FLAG, panel, session, record, prepare, sample

sys.path.insert(0, str(ROOT / "phase95g30"))
from verify_combined import host
from channel_find import load, exchange
from live_ignored import relay, raw

OP = "project_panel_restore"


def channel(vm):
    base = dict(load(), project_panel=True)
    grant = dict(base, project_panel_restore=True)
    event = dict(id=2, op=OP, row=dict(path="/fixture/ink.txt", line=1, column=0, detail="amber"))
    close = dict(id=3, op="project_panel_close", handle=0, turn=1)
    out = exchange(vm, [grant, event, close, dict(event, id=4)])
    assert (
        out[1:3] == [dict(id=2, effects=[], restored_panel=True), dict(id=3, effects=[])]
        and "error" in out[3]
    )
    for denied in (
        base,
        dict(base, config=dict(project_panel_restore=True)),
        dict(load(), project_panel_restore=True),
    ):
        assert "error" in exchange(vm, [denied, event])[-1]
    for before, after in [
        ('read("exported_panel"', 'read("filters"'),
        ("M.export_results_panel(false)", "M.export_results_panel(true)"),
        (
            "red.state.items = saved.items",
            "red.state.items = saved.items; saved.items[1].detail='forged'",
        ),
        ("M.export_results_panel(false)", 'red.ui.message("leak"); M.export_results_panel(false)'),
        (
            "M.export_results_panel(false)",
            'red.editor.open_location({path="ink.txt",line=1,column=0},"current")',
        ),
    ]:
        assert before in grant["source"]
        bad = dict(grant, source=grant["source"].replace(before, after))
        assert "error" in exchange(vm, [bad, event])[-1]


def denied(exe, vm, name, change):
    def modify(root, args):
        data = json.loads((root / "store.json").read_bytes())
        owner = data["owners"]["project_search"]
        key = "exported_panel:" + str(root)
        if name == "foreign-root":
            owner[key + "-other"] = owner.pop(key)
        elif name == "foreign-owner":
            data["owners"]["other"] = data["owners"].pop("project_search")
        elif name == "bad-intent":
            saved = data["owners"]["session_restore"]["latest:" + str(root)]
            saved["panels"]["panels"][0].update(unknown=2**63, text="forged-text")
        else:
            owner[key].update(change)
        (root / "store.json").write_text(json.dumps(data))

    # Inspect requests before the disposable home disappears.
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:

        def outside(root, args):
            modify(root, args)
            relay(Path(tmp), args, vm, "observe")

        record(exe, sample(name, "é ", deny=True), vm, modify=outside)
        sent = (Path(tmp) / ".trace").read_text()
        assert "forged-text" not in sent and not any(
            json.loads(line)[1].get("op") == OP for line in sent.splitlines()
        ), name


def delayed(exe, vm, change):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = prepare(root, sample("late"), vm)
        relay(root, args, vm, "hold-restore")
        script = root / ".relay"
        script.write_text(
            script.read_text().replace(
                "alter(stage, reply)\n",
                'alter("restore" if req.get("op")=="project_panel_restore" else stage, reply)\n',
            )
        )
        with session.launch(exe, root, args, settings=cfg) as run:
            session.start(run)
            panel.wait(run, lambda s: (root / ".waiting").exists() and NAME in s[-2])
            if change == "input":
                panel.send(run, "l")
            if change == "file":
                (root / NAME).write_text("changed\n")
            if change == "ignore":
                (root / ".ignore").write_text(NAME + "\n")
            if change == "state":
                original = root / "store.json"
                original.rename(root / "old")
                original.write_bytes((root / "old").read_bytes())
                original.chmod(0o600)
            (root / ".release").touch()
            time.sleep(0.4)
            s = panel.rows(run)
            assert panel.TITLE not in s[0] and s[-2].rstrip().endswith(
                "1:2" if change == "input" else "1:1"
            ), change
            session.end(run)


def lifecycle(exe, vm):
    with tempfile.TemporaryDirectory(dir="/private/tmp", prefix="rp") as d:
        root = Path(d)
        cfg, args = prepare(root, sample("close"), vm)
        args += ["--grant-project-open", GRANT, "--grant-project-panel-open", GRANT]
        with session.launch(exe, root, args, settings=cfg) as run:
            session.start(run)
            panel.wait(run, lambda s: panel.TITLE in s[0])
            run("send-keys", "-t", "pilot", "C-w", "w")
            time.sleep(0.25)
            raw(run, b"\r\x1b[<0;20;2M\x1b[<0;20;2m" * 2)
            time.sleep(0.2)
            assert panel.rows(run)[-2].rstrip().endswith("1:1")
            panel.send(run, "q")
            panel.wait(run, lambda s: panel.TITLE not in s[0])
            session.end(run)


def disabled(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, args = prepare(root, sample("disabled"), vm)
        del args[args.index(FLAG) : args.index(FLAG) + 2]
        with session.launch(exe, root, args, settings=cfg) as run:
            session.start(run)
            panel.wait(run, lambda s: "Loaded project_search" in s[-1])
            time.sleep(0.35)
            screen = panel.rows(run)
            assert "[No Name]" in screen[-2] and panel.TITLE not in screen[0]
            session.end(run)


def test(exe, vm):
    channel(vm)
    disabled(exe, vm)
    cases = {
        "stale": dict(detail="forged-text"),
        "bad-byte": dict(column=1),
        "end": dict(column=8),
        "negative": dict(line=-1),
        "moved": dict(line=0),
        "foreign-owner": {},
        "bad-intent": {},
        "foreign-root": {},
        "unknown": dict(extra=0),
        "wrong-command": dict(command="project_search/Other"),
    }
    for p in ("../ink.txt", "other.txt", ".config", "store.json", "sub/ink.txt"):
        cases[p] = dict(path=p)
    for name, change in cases.items():
        denied(exe, vm, name, change)
    late = ["input", "file", "ignore", "state"]
    for name in late:
        delayed(exe, vm, name)
    lifecycle(exe, vm)
    return ["channel", "no-opt-in", "non-navigable-close", *cases, *["late-" + n for n in late]]


if __name__ == "__main__":
    if "--demo" in sys.argv:
        from terminal import configure, environment

        with tempfile.TemporaryDirectory(dir="/private/tmp", prefix="rp") as d:
            root = Path(d)
            cfg, args = prepare(root, sample("demo", word="amber ink"), ROOT / "bin/red-k1-plugins")
            configure(root, cfg, None)
            raise SystemExit(
                subprocess.run(
                    [ROOT / "bin/red-k1", *args], cwd=root, env=environment(root)
                ).returncode
            )
    results = {}
    for mode in host.MODES:
        results[mode] = test(host.program(mode), host.worker(mode))
        print(mode, len(results[mode]), "controls passed", flush=True)
    (WORK / "controls.json").write_text(json.dumps(results, indent=2) + "\n")
