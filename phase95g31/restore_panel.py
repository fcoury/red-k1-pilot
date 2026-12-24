"""Seed G.3's single window and observe G.24's panel without focusing it."""

import json
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g31"
sys.path[:0] = [str(ROOT / p) for p in ("phase95g3", "phase95g24")]
import reference_r as session
import reference_panel as panel
from cases_r import case, entry
from baseline import red, digest, encode, receipts, compare, PROFILES, STORE

FLAG = "--grant-project-panel-restore"
GRANT = panel.GRANT
NAME = "ink.txt"
ID = "project-search-results"


def sample(name, prefix="", word="amber", line=1, **kw):
    return dict(name=name, prefix=prefix, word=word, line=line, **kw)


def public():
    return [
        sample("visible"),
        sample("reverse", reverse=True),
        sample("no-intent", intent=False),
        sample("hidden", visible=False),
        sample("absent", saved=False),
        sample("unicode", "é "),
        sample("wide", "月 "),
        sample("nested-lines", "  ", line=3),
        sample("light", light=True),
    ]


def variants(seed):
    rng = random.Random(seed)
    return [
        sample(
            f"reserved-{i}",
            rng.choice(["", "  ", "é ", "月 "]),
            f"w{rng.getrandbits(20):05x}",
            rng.randrange(1, 6),
            reverse=bool(i % 2),
            light=bool(i % 3),
        )
        for i in range(8)
    ]


def prepare(root, c, worker=None, mutant=False):
    file = root / NAME
    text = c["prefix"] + c["word"]
    file.write_text("alpha\n" * c["line"] + text + "\n")
    state = session.snapshot(root, case("seed", [entry(0, NAME, 0, 0)], 0))
    intent = dict(id=ID, kind="row", visible=c.get("visible", True), side="right", vertical_size=64)
    if c.get("intent", True):
        state["panels"]["panels"].append(intent)
    line, col = c["line"], len(c["prefix"].encode())
    cfg = "wrap=false\n" + ('theme="red-light.json"\n' if c.get("light") else "")
    scripts = [session.PLUGIN, panel.PLUGIN]
    if c.get("reverse"):
        scripts.reverse()
    detail = c.get("detail", text)
    if worker:
        row = dict(command=GRANT, path=NAME, line=line, column=col, detail=detail)
        args = [
            "--plugin-host",
            str(worker),
            "--plugin-state",
            "store.json",
            "--grant-restore",
            "session_restore",
            "--grant-project-search",
            GRANT,
            "--grant-project-panel",
            GRANT,
            FLAG,
            GRANT,
        ]
        for script in scripts:
            shutil.copyfile(script, root / script.name)
            args += ["--plugin", script.name]
        data = {"session_restore": {"latest:" + str(root): state}, "project_search": {}}
        if c.get("saved", True):
            data["project_search"]["exported_panel:" + str(root)] = row
        path = session.private(root, None)
        path.write_bytes(encode(dict(red_plugin_state=1, owners=data)))
    else:
        args = []
        folder = root / "red/plugins"
        folder.mkdir(parents=True)
        cfg += "[plugins]\n"
        for script in scripts:
            alias = "trial" if script == session.PLUGIN else "search31"
            cfg += f'{alias}="{script.name}"\n'
            shutil.copyfile(script, folder / script.name)
        if mutant:
            script = folder / panel.PLUGIN.name
            script.write_text(
                script.read_text().replace("and util.boolean(pane.visible)", "and false")
            )
        loc = dict(path=str(file), line=line, column=col)
        item = dict(
            id=f"{file}:{line}:{col}",
            detail=detail,
            data=dict(location=dict(loc, column_encoding="utf8-byte")),
        )
        values = {"trial:latest": state}
        if c.get("saved", True):
            values["search31:exported_panel"] = dict(
                items=[item],
                query=c["word"],
                hidden=False,
                ignored=False,
                follow=False,
                regex=True,
                preview=True,
                truncated=False,
            )
        (root / "red/preferences.json").write_bytes(encode(dict(plugin_storage=values)))
    return cfg, args


def record(exe, c, worker=None, mutant=False, modify=None):
    with tempfile.TemporaryDirectory(dir="/private/tmp", prefix="rp") as d:
        root = Path(d).resolve()
        cfg, args = prepare(root, c, worker, mutant)
        if modify:
            modify(root, args)
        state = root / "store.json"
        before = state.read_bytes() if worker else None
        original = (root / NAME).read_bytes()
        expected = (
            all(c.get(k, True) for k in ("intent", "visible", "saved"))
            and not mutant
            and not c.get("deny")
        )
        with session.launch(exe, root, args, settings=cfg) as run:
            session.start(run)
            panel.wait(run, lambda s: NAME in s[-2] and (not expected or panel.TITLE in s[0]))
            time.sleep(0.35)
            s = panel.rows(run)
            shown = panel.TITLE in s[0]
            assert (
                shown == expected
                and s[-2].rstrip().endswith("1:1")
                and "[+]" not in s[-2]
                and "NORMAL" in s[-2]
            ), s[-2:]
            content = []
            if shown:
                view = panel.inspect(run, root, 80, c.get("light", False))
                # A wide editor character shifts the Python string index of
                # the panel. Anchor its row to the physical root instead.
                content = [
                    line[line.index(str(root)) :].rstrip().replace(str(root), "<root>", 1)
                    for line in s
                    if str(root) + "/" in line
                ]
                assert view["position"] == "1:1" and view["mode"] == "NORMAL"
            assert len(content) == int(shown)
            panel.send(run, "l")
            after = panel.wait(run, lambda s: s[-2].rstrip().endswith("1:2") and NAME in s[-2])
            session.end(run)
        assert (root / NAME).read_bytes() == original and (
            not worker or before == state.read_bytes()
        )
        return dict(
            name=c["name"],
            panel=shown,
            rows=content,
            file=NAME,
            cursor=after[-2].split()[-1],
            mode=s[-2].split()[0],
            dirty="[+]" in after[-2],
        )
