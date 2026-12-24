"""Real edits and the shipped AgentHistory command in the existing terminal driver."""

import random
import re
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g33"
sys.path[:0] = [str(ROOT / p) for p in ("phase95g3", "phase95g31")]
from reference_r import launch, start, command, keys, send, rows, end
from verify_g import wait, install

GRANT = ["--grant-history", "agent/AgentHistory"]
DOC = "first\nsecond\n"


def sample(name, edit="", steps=(), **options):
    return dict(name=name, edit=edit, steps=steps, **options)


def public():
    return [
        sample("select", "iabc<Esc>jAxyz<Esc>", ["j", "k"]),
        sample("empty"),
        sample("insert", "iink<Esc>", ["a", "a"]),
        sample("delete", "iabc<Esc>jx", ["Down", "Up"], wide=True),
        sample("undone", "iabc<Esc>jAxyz<Esc>u", ["Down"], escape=True),
        sample("unicode", "ié月<Esc>", wide=True),
        sample("boundary", "x", ["k", "j"], escape=True),
        sample("blank-line", enter=True),
        sample("literal", "irevert @@ line 49 @@<Esc>"),
    ]


def variants(seed):
    rng = random.Random(seed)
    return [
        sample(
            f"reserved-{i}",
            f"i{rng.getrandbits(20):05x}<Esc>jA{rng.choice(['oak', 'azul', '月'])}<Esc>",
            rng.choice([["j"], ["Down", "Up"], ["a", "a"]]),
            wide=bool(i % 2),
            escape=i % 3 == 0,
        )
        for i in range(6)
    ]


def prepare(root, vm, mutant=False):
    (root / "ink.txt").write_text(DOC)
    plugins = root if vm else root / "red/plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    install(plugins, "agent")
    if mutant:
        src = plugins / "agent/history.lua"
        src.write_text(src.read_text().replace('local who = "you"', 'local who = "wrong"'))
    if vm:
        return ["--plugin-host", str(vm), "--plugin", "agent.lua", *GRANT], "wrap=false"
    return [], 'wrap=false\n[plugins]\nhistory33="agent.lua"'


def frame(run, vm):
    def ready(s):
        return s[0].strip() == "Edit history" and any(
            "@@ line " in r or "edits yet" in r for r in s
        )

    s = wait(run, ready)
    if vm:
        assert "revert" not in "\n".join(s[-2:]).lower()
        if any("No edits yet" in r or "No agent edits yet" in r for r in s):
            assert "r reverts" not in "\n".join(s)
    listing = []
    preview = []
    for line in s:
        left, bar, right = line.partition("│")
        if left.strip().startswith(("›· ink.txt ", "· ink.txt ")):
            listing.append(" ".join(left.split()))
        detail = (right if bar else line).strip()
        hunk = re.fullmatch(r"(?:@ )?(@@ line \d+ @@)", detail)
        change = re.fullmatch(r"(\d+)\s+([+−](?: .*)?)", detail)
        if hunk:
            preview.append(hunk[1])
        elif change:
            preview.append(f"{change[1]} {change[2]}")
        elif detail in ("No edits yet", "No agent edits yet"):
            preview.append(detail)
    assert preview and (not listing or sum(r.startswith("›") for r in listing) == 1)
    return [s[1].strip(), listing, preview]


def record(exe, c, vm=None, mutant=False):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        args, cfg = prepare(root, vm, mutant)
        with launch(exe, root, [*args, "ink.txt"], settings=cfg) as run:
            start(run)
            if vm:
                wait(run, lambda s: "Loaded agent" in s[-1])
            if c.get("wide"):
                run("resize-window", "-t", "pilot", "-x", "104", "-y", "24")
            if c.get("enter"):
                keys(run, ["i", "Enter", "Escape"])
            else:
                send(run, c["edit"])
            time.sleep(0.15)
            command(run, "AgentHistory")
            frames = []
            for key in ["", *c["steps"]]:
                if key:
                    keys(run, [key])
                time.sleep(0.13)
                frames.append(frame(run, vm))
            keys(run, ["Escape" if c.get("escape") else "q"])
            screen = wait(run, lambda s: "NORMAL" in s[-2] and "ink.txt" in s[-2])
            end(run)
        assert (root / "ink.txt").read_text() == DOC
        return dict(
            name=c["name"],
            panel=True,
            rows=frames,
            mode=screen[-2].split()[0],
            dirty="[+]" in screen[-2],
            cursor=screen[-2].split()[-1],
            text=[s.strip() for s in screen[:2]],
        )
