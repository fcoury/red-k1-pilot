"""Run the unchanged tree command in a real editor with its home outside the listing."""

import random
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g35"
sys.path[:0] = [str(ROOT / n) for n in ("phase95g3", "phase95g31")]
from reference_r import red, launch, start, keys, end, command, rows
from verify_g import wait, install

GRANT = ["--grant-files", "neotree/NeoTree"]


def sample(name, entries=(), steps=(), active=False):
    return dict(name=name, entries=entries, steps=steps, active=active)


def public():
    return [
        sample("mixed", ["beta.txt", "docs/", "A.md", "build/"], ["j", "Down", "Up"]),
        sample("empty", [], ["j", "k"]),
        sample("active", ["src/", "zz.txt"], ["j", "k"], True),
        sample("file", ["a file.txt"], ["Down", "Down"]),
        sample("unicode", ["雪.txt"], ["j", "k"]),
        sample("folder", ["samples/"], ["k", "j"]),
        sample("sorted", ["Zoo/", "abc/", "file 2.txt", "B.doc"], ["j", "j", "j"]),
        sample("case", ["Émile.txt", "éclair.txt"], ["j"]),
        sample("literal", ["▸z.txt", "A│B.txt"], ["Down"]),
    ]


def variants(seed):
    rng = random.Random(seed)
    return [
        sample(
            f"reserved-{i}",
            [f"f{rng.getrandbits(20):05x}.txt", "sub/"],
            rng.choice([["j"], ["Down", "Up"], ["k", "j"]]),
            bool(i % 2),
        )
        for i in range(6)
    ]


def setup(home, c, exe, vm, mutant=False):
    project = home / "files"
    project.mkdir()
    note = (project if c["active"] else home) / "note.txt"
    note.write_text("original\nsecond\n")
    for name in c["entries"]:
        p = project / name
        if name.endswith("/"):
            p.mkdir()
            (p / "nested.txt").touch()
        else:
            p.touch()
    plugins = home if vm else home / "red/plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    install(plugins, "neotree")
    if mutant:
        path = plugins / "neotree/navigation.lua"
        path.write_text(
            path.read_text().replace(
                "local entries = listing.entries", "local entries = red.array()"
            )
        )
    args = ["--root", str(project)]
    cfg = "wrap=false"
    if vm:
        args += ["--plugin-host", str(vm), "--plugin", "neotree.lua", *GRANT]
    else:
        # The old launcher adds --root for a binary named red. Set our own
        # project explicitly so config, cache and guest files cannot appear.
        alias = home / "original"
        alias.symlink_to(exe)
        exe = alias
        cfg += '\n[plugins]\ntrial="neotree.lua"'
    return exe, [*args, str(note)], cfg


def frame(run, vm):
    screen = wait(run, lambda s: "│" in s[0] and "original" in s[0] and "files" in s[0])
    selected = []
    labels = []
    for i, line in enumerate(screen[:-2]):
        left, divider, _ = line.rpartition("│")
        assert divider
        left = left.rstrip()
        if not left:
            continue
        if vm:
            if left.startswith("›"):
                selected.append(i)
            directory = left[1:5] == "  ▸ "
            assert left[1:3] == "▾ " if not i else directory or left[1:5] == "    "
            name = left[5:] if i else left[3:]
        else:
            icon, space, name = left.lstrip().partition(" ")
            assert icon and space
            directory = icon == "\ue5ff"
        kind = "root" if not i else ("directory" if directory else "file")
        assert name and "Loading..." not in name
        labels.append([kind, name])
    if not vm:
        selected = [
            i
            for i, r in enumerate(rows(run, True)[:-2])
            if "48;2;97;97;102m" in r.rpartition("│")[0]
        ]
    assert len(selected) == 1 and "second" in screen[1]
    return [labels, selected[0]]


def record(exe, c, vm=None, mutant=False):
    with tempfile.TemporaryDirectory() as d:
        home = Path(d).resolve()
        program, args, cfg = setup(home, c, exe, vm, mutant)
        with launch(program, home, args, settings=cfg) as run:
            start(run)
            if vm:
                wait(run, lambda s: "Loaded neotree" in s[-1])
            command(run, "NeoTree")
            frames = []
            for step in ["", *c["steps"]]:
                if step:
                    keys(run, [step])
                time.sleep(0.20 if not step else 0.06)
                frames.append(frame(run, vm))
            keys(run, ["q"])
            s = wait(run, lambda s: "│" not in s[0] and "original" in s[0])
            end(run)
        assert Path(args[-1]).read_text() == "original\nsecond\n"
        return dict(
            name=c["name"],
            rows=frames,
            mode=s[-2].split()[0],
            cursor=s[-2].split()[-1],
            dirty="[+]" in s[-2],
        )
