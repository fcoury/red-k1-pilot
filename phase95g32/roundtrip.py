"""G.4 startup and exit with the frozen G.24 export and G.31 read-only panel."""

import json
from pathlib import Path
import random
import shutil
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g32"
sys.path[:0] = [str(ROOT / p) for p in ("phase95g31", "phase95g4", "phase95g3")]
import restore_panel as prior
import reference_x as session
from restore_panel import NAME, GRANT, panel, sample

SAVE = "--grant-project-panel-save"
SECOND = "cyan37"


def public():
    return [
        sample("ordinary", "light "),
        sample("closed", close=True),
        sample("none", export=False),
        sample("accent", "é "),
        sample("later", "  ", line=4),
        sample("repeat", again=True),
        sample("reverse", reverse=True),
        sample("light", light=True),
        sample("wide", "月 "),
        sample("combining", "e\u0301 "),
    ]


def variants(seed):
    rng = random.Random(seed)
    return [
        sample(
            f"reserved-{n}",
            rng.choice(["é ", "  ", "plain "]),
            f"k{rng.getrandbits(24):06x}",
            rng.randrange(1, 5),
            reverse=bool(n % 2),
            again=n % 3 == 0,
        )
        for n in range(8)
    ]


def setup(root, c, vm, mutant=False):
    body = "first\n" * c["line"] + c["prefix"] + c["word"] + " ink\nsecond " + SECOND + " event\n"
    cfg = session.prepare(
        root,
        dict(files={NAME: body, ".ignore": "red/\n*.lua\nstate.json\n"}, wrap=False),
        vm,
        False,
    )
    script = (root if vm else root / "red/plugins") / panel.PLUGIN.name
    shutil.copyfile(panel.PLUGIN, script)
    if mutant:
        src = script.read_text()
        script.write_text(src.replace("if not red.state.panel_open then", "if true then"))
    if not vm:
        cfg += '\nsearch32="project_search.lua"'
    if c.get("light"):
        cfg = 'theme="red-light.json"\n' + cfg
    return cfg


def arguments(vm, save, c, permission="both"):
    if not vm:
        return []
    args = session.arguments(vm, save)
    if permission == "session":
        return args
    project = ["--plugin", panel.PLUGIN.name]
    if c.get("reverse"):
        args[2:2] = project
    else:
        args += project
    args += ["--grant-project-search", GRANT]
    if permission != "search":
        args += ["--grant-project-panel", GRANT]
    if permission == "both":
        args += [SAVE if save else prior.FLAG, GRANT]
    return args


def export(run, root, c):
    panel.command(run, "ProjectSearch")
    panel.capture(run, "")
    panel.send(run, c["word"])
    panel.capture(run, c["word"])
    panel.export(run)
    if c.get("again") or c.get("change"):
        run("send-keys", "-t", "pilot", *(["BSpace"] * len(c["word"])))
        panel.send(run, SECOND)
        panel.capture(run, SECOND)
        if c.get("again"):
            panel.export(run)
    panel.key(run, "Escape")
    panel.snapshot(run, root, 80, light=c.get("light", False))
    panel.key(run, "q" if c.get("close") else "Escape")
    panel.wait(run, lambda s: (panel.TITLE in s[0]) != c.get("close", False))
    time.sleep(0.14)


def save(root, exe, vm, c, cfg, permission="both"):
    args = arguments(vm, True, c, permission)
    with session.launch(exe, root, [*args, NAME], settings=cfg) as run:
        session.start(run)
        if vm:
            panel.wait(
                run,
                lambda s: "Loaded " + ("session_restore" if c.get("reverse") else "project_search")
                in s[-1],
            )
        else:
            time.sleep(0.2)
        if c.get("export", True):
            export(run, root, c)
        session.end(run)


def reopen(root, exe, vm, c, cfg, shown, permission="both"):
    with session.launch(exe, root, arguments(vm, False, c, permission), settings=cfg) as run:
        session.start(run)
        panel.wait(run, lambda s: NAME in s[-2] and (not shown or panel.TITLE in s[0]))
        time.sleep(0.35)
        screen = panel.rows(run)
        present = panel.TITLE in screen[0]
        assert shown == present and screen[-2].rstrip().endswith("1:1")
        # As in G.31, character indexes can differ from display columns.
        content = [
            line[line.index(str(root)) :].rstrip().replace(str(root), "<root>", 1)
            for line in screen
            if str(root) + "/" in line
        ]
        assert len(content) == int(present), (c["name"], content)
        panel.send(run, "l")
        panel.wait(run, lambda s: s[-2].rstrip().endswith("1:2"))
        view = session.frame(run, [NAME])
        session.end(run)
    return dict(
        name=c["name"],
        panel=present,
        rows=content,
        **{k: view[k] for k in ("active", "mode", "dirty")},
        cursor=view["position"],
    )


def record(exe, c, vm=None, mutant=False):
    with tempfile.TemporaryDirectory(dir="/private/tmp", prefix="rp") as d:
        root = Path(d)
        cfg = setup(root, c, vm, mutant)
        original = (root / NAME).read_bytes()
        save(root, exe, vm, c, cfg)
        shown = c.get("export", True) and not c.get("close") and not mutant
        if vm:
            snapshot = session.saved_session(root, vm)
            assert snapshot["panels"] == dict(panels=[], focused=None)
            before = (root / "state.json").read_bytes()
            assert c["word"].encode() not in before and SECOND.encode() not in before
        result = reopen(root, exe, vm, c, cfg, shown)
        assert (root / NAME).read_bytes() == original
        if vm:
            assert before == (root / "state.json").read_bytes()
        return result
