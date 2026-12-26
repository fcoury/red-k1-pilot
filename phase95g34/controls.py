"""Exercise the installed dashboard and probe the process boundary in disposable repos."""

import json
import shutil
import subprocess
import sys
import time
from dashboard import (
    ROOT,
    WORK,
    GRANT,
    arguments,
    fixture,
    public,
    dashboard,
    contents,
    launch,
    start,
    wait,
    command,
    keys,
    end,
)
from terminal import rows, configure, environment

sys.path.insert(0, str(ROOT / "phase95g30"))
from verify_combined import host
from live_ignored import relay


def exercise(exe, vm, case):
    with fixture(public()[0]) as (root, repo):
        args = arguments(vm, repo)
        relay(root, [None, None], vm, "observe")
        args[args.index("--plugin-host") + 1] = str(root / ".relay")
        meta = repo / ".git"
        error = "Git status failed"
        if case == "absent":
            args.remove(GRANT[0])
            args.remove(GRANT[1])
            error = "Unknown plugin command"
        elif case == "config":
            (meta / "config").write_text(
                '[filter "trial"]\nclean = /no/such/program\n[core]\nfsmonitor = /no/such/program\n'
            )
            (repo / ".gitattributes").write_text("* filter=trial\n")
        elif case == "redirect":
            (meta / "commondir").write_text("..\n")
        elif case == "link":
            (meta / "info").mkdir(exist_ok=True)
            (meta / "info/exclude").symlink_to(root / "note.txt")
        elif case == "forged":
            peer = root / ".relay"
            peer.write_text(
                peer.read_text().replace(
                    "            alter(stage, reply)",
                    '            if reply.get("method") == "SpawnProcess": reply["params"]["args"] += ["--ignored"]',
                )
            )
            error = "Process access denied"
        elif case == "broken":
            (meta / "index").write_bytes(b"truncated")
        elif case == "unsafe":
            (repo / "extra\nrow").write_text("unsafe name\n")
            error = "Invalid dialog parameters"
        snapshot = contents(repo)
        with launch(exe, root, args) as run:
            start(run)
            wait(
                run, lambda s: ("Plugin load failed" if case == "absent" else "Loaded git") in s[-1]
            )
            if case == "swap":
                repo.rename(root / "old")
                shutil.copytree(root / "old", repo)
            command(run, "GitDashboard")
            if case != "allowed":
                wait(run, lambda s: error in s[-1] and s[0].strip() == "1 original")
            else:
                initial = wait(run, lambda s: s[0].strip() == "Git")
                assert dashboard(initial)["selected"] == 2
                assert "stage file" not in str(initial) and "Loading" not in str(initial)
                keys(run, ["Down"])
                wait(run, lambda s: s[5].startswith("›"))
                keys(run, ["k"])
                wait(run, lambda s: s[3].startswith("›"))
                keys(run, ["suxSUxcfpPyr?R", "Enter"])
                time.sleep(0.1)
                assert rows(run) == initial
                keys(run, ["qx"])
                wait(run, lambda s: s[0].strip() == "1 original" and "[+]" not in s[-2])
                assert contents(repo) == snapshot
                (repo / "new.txt").write_text("added between commands\n")
                snapshot = contents(repo)
                command(run, "GitDashboard")
                wait(run, lambda s: any("new.txt" in line for line in s))
                keys(run, ["Escape"])
                wait(run, lambda s: s[0].strip() == "1 original")
            end(run)
        assert contents(repo) == snapshot and (root / "note.txt").read_text() == "original\n"
        messages = [json.loads(s)[1] for s in (root / ".trace").read_text().splitlines()]
        replies = [m["response"].get("value") for m in messages if "response" in m]
        if case == "allowed":
            assert len(replies) == 4 and replies[1::2] == [None, None]
            assert all(v["code"] == 0 and v["line"].endswith("\0") for v in replies[::2])
            assert replies[0]["process_id"] != replies[2]["process_id"]
        elif case != "unsafe":
            assert not any(v and "line" in v for v in replies)
    return case


def test(exe, vm):
    with fixture(public()[1]) as (root, repo):
        for n in range(501):
            (repo / f"x{n:03d}").touch()
        before = contents(repo)
        with launch(exe, root, arguments(vm, repo)) as run:
            wait(run, lambda s: "Loaded git" in s[-1])
            command(run, "GitDashboard")
            wait(run, lambda s: any("x000" in r for r in s))
            keys(run, ["j" * 501])
            wait(
                run,
                lambda s: any("status limited to 500 entries" in r for r in s)
                and any(r.startswith("›x499") for r in s),
                seconds=12,
            )
            keys(run, ["q"])
            wait(run, lambda s: "NORMAL" in s[-2])
            end(run)
        assert contents(repo) == before
    return ["limit"] + [
        exercise(exe, vm, k)
        for k in "allowed absent config redirect link swap forged broken unsafe".split()
    ]


def demo():
    with fixture(public()[0]) as (root, repo):
        (repo / "notes.txt").write_text("untracked\n")
        configure(root, "wrap=false", None)
        args = arguments(ROOT / "bin/red-k1-plugins", repo)
        return subprocess.run(
            [ROOT / "bin/red-k1", *args], cwd=root, env=environment(root)
        ).returncode


if __name__ == "__main__":
    if "--demo" in sys.argv:
        raise SystemExit(demo())
    results = {}
    for mode in host.MODES:
        results[mode] = test(host.program(mode), host.worker(mode))
        print(mode, results[mode], flush=True)
    (WORK / "controls.json").write_text(json.dumps(results, indent=2) + "\n")
