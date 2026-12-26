"""Compare the shipped Git dashboard with Red's isolated process fixture."""

import json
import random
import re
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WORK = ROOT / ".work/phase95g34"
sys.path[:0] = [str(ROOT / n) for n in ("phase95g3", "phase95g31")]
from reference_r import launch, start, command, keys, end, red, digest
from verify_g import wait, install
from terminal import environment

GRANT = ["--grant-git-status", "git/GitDashboard"]
STATUS = ["status", "--porcelain=v2", "--branch", "--show-stash", "-z", "--untracked-files=all"]


def public():
    return [
        dict(name=k, branch="pilot", path=p)
        for k, p in (
            ("both", "stage.txt"),
            ("clean", "ok.txt"),
            ("new", "new file.txt"),
            ("staged", "snow.txt"),
            ("delete", "old.txt"),
            ("rename", "old name.txt"),
            ("nested", "dir/leaf.txt"),
            ("edit", "azul月.txt"),
            ("unborn", "fresh.txt"),
        )
    ]


def variants(seed):
    rng = random.Random(seed)
    return [
        dict(c, branch=f"b{rng.getrandbits(20):05x}", path=f"{rng.getrandbits(20):05x} file.txt")
        for c in rng.sample(public(), 6)
    ]


def git(repo, *args):
    env = dict(
        PATH="/usr/bin:/bin",
        LC_ALL="C",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_ATTR_NOSYSTEM="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_TERMINAL_PROMPT="0",
    )
    return subprocess.check_output(
        [
            "/usr/bin/git",
            "--no-pager",
            "--no-lazy-fetch",
            "--no-optional-locks",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "core.fsmonitor=false",
            *args,
        ],
        cwd=repo,
        env=env,
        stdin=subprocess.DEVNULL,
        timeout=5,
    )


def contents(repo):
    return {
        str(p.relative_to(repo)): (p.stat().st_mtime_ns, digest(p.read_bytes()))
        for p in repo.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


@contextmanager
def fixture(c):
    with tempfile.TemporaryDirectory(dir="/private/tmp", prefix="red-git-") as d:
        root = Path(d)
        repo = root / "repo"
        repo.mkdir(mode=0o700)
        install(root, "git")
        (root / "note.txt").write_text("original\n")
        git(repo, "init", "--template=", "-q", "-b", c["branch"])
        (repo / ".git/config").unlink()
        name = c["name"]
        path = repo / c["path"]
        path.parent.mkdir(exist_ok=True)
        if name != "unborn":
            initial = repo / "base" if name in ("new", "nested", "staged") else path
            initial.write_text("initial\n")
            git(repo, "add", ".")
            git(
                repo,
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=f@example.invalid",
                "commit",
                "-qm",
                "base",
            )
        if name == "delete":
            path.unlink()
        elif name == "rename":
            git(repo, "mv", c["path"], "renamed.txt")
        elif name != "clean":
            path.write_text("changed locally\n")
            if name in ("both", "staged"):
                git(repo, "add", c["path"])
            if name == "both":
                path.write_text("changed again\n")
        yield root, repo


def arguments(vm, repo):
    return [
        "--root",
        str(repo),
        "--plugin-host",
        str(vm),
        "--plugin",
        "git.lua",
        *GRANT,
        "note.txt",
    ]


def dashboard(screen, reference=False):
    assert screen[0].strip() == "Git" and "(no upstream)" in screen[1]
    if reference:
        assert screen[2].strip() == "› Changes"
        stop = next(i for i, line in enumerate(screen) if line.startswith("─"))
        body = screen[3:stop]
    else:
        assert screen[-1].strip() == "q/Esc close  j/k move"
        body = screen[2:-1]
    result = []
    selected = 0
    for r in body:
        line = r.strip()
        if not line:
            continue
        if line == "Working tree clean" or line.startswith("▾ "):
            result.append(" ".join(line.split()))
        elif re.search(r"  [+~?!R−]$", line):
            if line.startswith("›"):
                assert not selected
                selected = len(result) + 1
                line = line[1:].strip()
            if reference:
                line = re.sub(r"^[\ue000-\uf8ff\U000f0000-\U0010ffff]\s+", "", line)
            result.append(" ".join(line.split()))
        else:
            raise ValueError("unexpected Git workspace row")
    assert result and (selected or result == ["Working tree clean"])
    return dict(branch=screen[1].strip(), rows=result, selected=selected)


def record(exe, c, vm=None, mutant=False):
    with fixture(c) as (root, repo):
        before = contents(repo)
        if not vm:
            output = git(repo, *STATUS, "--ignore-submodules=all").decode()
            if mutant:
                src = root / "git/status.lua"
                src.write_text(src.read_text().replace('local label = "~"', 'local label = "?"'))
            steps = [
                dict(process="git", value=v)
                for v in (dict(type="stdout", line=output), dict(type="exit", code=0))
            ]
            config = dict(
                command="GitDashboard", processes=["git"], defer=["GetConfig"], steps=steps
            )
            (root / "input.json").write_text(json.dumps(config))
            reply = subprocess.check_output(
                [exe, "plugin", "try", "git.lua", "--fixture", "input.json", "--json"],
                cwd=root,
                env=environment(root),
                timeout=10,
            )
            data = json.loads(reply)["data"]
            assert "SpawnProcess" in data["calls"] and "UpdateWorkspace" in data["calls"]
            view = dashboard(data["screen"], reference=True)
        else:
            with launch(exe, root, arguments(vm, repo)) as run:
                start(run)
                wait(run, lambda s: "Loaded git" in s[-1])
                command(run, "GitDashboard")
                view = dashboard(
                    wait(run, lambda s: s[0].strip() == "Git" and "(no upstream)" in s[1])
                )
                keys(run, ["q"])
                s = wait(run, lambda s: "NORMAL" in s[-2] and "note.txt" in s[-2])
                assert "original" in s[0] and "[+]" not in s[-2] and s[-2].endswith("1:1")
                end(run)
        assert contents(repo) == before and (root / "note.txt").read_text() == "original\n"
        return dict(name=c["name"], **view)
