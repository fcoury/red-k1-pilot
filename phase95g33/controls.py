"""Check the installed command, its worker traffic and the read-only boundary."""

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from history import (
    ROOT,
    WORK,
    GRANT,
    DOC,
    prepare,
    launch,
    start,
    send,
    wait,
    command,
    end,
    keys,
    frame,
)

sys.path.insert(0, str(ROOT / "phase95g30"))
from verify_combined import host
from live_ignored import relay
from terminal import configure, environment


def exercise(exe, vm, case):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        args, cfg = prepare(root, vm)
        if case == "denied":
            args = args[:-2]
        relay(root, args, vm, "observe")
        trace = root / ".trace"
        if case == "forged":
            peer = root / ".relay"
            peer.write_text(
                peer.read_text().replace(
                    "            alter(stage, reply)",
                    '            if reply.get("method") == "EditHistory": reply["method"] = "RevertTransaction"',
                )
            )
        with launch(exe, root, [*args, "ink.txt"], settings=cfg) as run:
            start(run)
            expected = "Plugin load failed" if case == "denied" else "Loaded agent"
            wait(run, lambda s: expected in s[-1])
            send(run, "iabc<Esc>jAxyz<Esc>")
            before = wait(run, lambda s: "secondxyz" in s[1] and "NORMAL" in s[-2])
            command(run, "AgentHistory")
            if case in ("denied", "forged"):
                wait(
                    run,
                    lambda s: s[-1].strip()
                    and s[-1].strip() != "Running..."
                    and not s[-1].startswith(":"),
                )
            else:
                first = frame(run, vm)
                assert first[2][-1] == "2 + xyz"
                position = trace.stat().st_size
                keys(run, ["r"])
                time.sleep(0.12)
                assert frame(run, vm) == first and trace.stat().st_size == position
                for key in "jk" * 9 + "j":
                    keys(run, [key])
                    detail = "+ abc" if key == "j" else "+ xyz"
                    wait(run, lambda s: any(detail in l for l in s))
                keys(run, ["a"])
                wait(run, lambda s: any("No agent edits yet" in l for l in s))
                assert not frame(run, vm)[1]
                keys(run, ["a"])
                wait(run, lambda s: any("+ abc" in l for l in s))
                assert frame(run, vm)[1][1].startswith("›")
                keys(run, ["qx"])
                wait(run, lambda s: "NORMAL" in s[-2])
                send(run, ":AgentHistory")
                wait(run, lambda s: s[-1].strip() == ":AgentHistory")
                run("send-keys", "-t", "pilot", "Enter", "a")
                wait(run, lambda s: any("No agent edits yet" in l for l in s))
                keys(run, ["q"])
            screen = wait(run, lambda s: "NORMAL" in s[-2] and "ink.txt" in s[-2])
            assert screen[:2] == before[:2] and screen[-2] == before[-2]
            end(run)
        assert (root / "ink.txt").read_text() == DOC
        messages = [json.loads(line)[1] for line in trace.read_text().splitlines()]
        answers = [m["response"].get("value") for m in messages if "response" in m]
        if case == "allowed":
            assert [a["action"] for a in answers if a and "action" in a] == ["select"] * 19 + [
                "a",
                "a",
                "a",
            ]
            assert answers[-1] is None and answers[0]["entries"][0]["added"] == 1
        else:
            assert not any(a and "entries" in a for a in answers)
        return case


def test(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d) / "project"
        root.mkdir()
        args, cfg = prepare(root, vm)
        for bad in (GRANT, ["--grant-history", "agent/Agent"], ["--grant-workspace", GRANT[1]]):
            p = subprocess.run(
                [exe, *args, *bad], cwd=root, env=environment(root), capture_output=True, timeout=5
            )
            assert p.returncode == 1 and b"history" in p.stderr.lower()
        outside = Path(d) / "ink.txt"
        outside.write_text("other\n")
        original = "x" * 64 + DOC
        (root / "ink.txt").write_text(original)
        with launch(exe, root, [*args, "ink.txt", str(outside)], settings=cfg) as run:
            wait(run, lambda s: "Loaded agent" in s[-1])
            send(run, "x" * 64)
            wait(run, lambda s: s[0].strip() == "1 first")
            command(run, "bn")
            wait(run, lambda s: s[0].strip() == "1 other")
            send(run, "ioutside<Esc>")
            command(run, "AgentHistory")
            s = wait(run, lambda s: "65 edits across 2 files" in s[1])
            assert "[2] ink.txt" in s[2] and d not in "\n".join(s)
            keys(run, ["q"])
            wait(run, lambda s: "outsideother" in s[0])
            end(run)
        assert outside.read_text() == "other\n" and (root / "ink.txt").read_text() == original
    return ["same-name-65"] + [exercise(exe, vm, k) for k in ("allowed", "denied", "forged")]


def demo():
    with tempfile.TemporaryDirectory(dir="/private/tmp") as d:
        root = Path(d)
        args, cfg = prepare(root, ROOT / "bin/red-k1-plugins")
        configure(root, cfg, None)
        return subprocess.run(
            [ROOT / "bin/red-k1", *args, "ink.txt"], cwd=root, env=environment(root)
        ).returncode


if __name__ == "__main__":
    if "--demo" in sys.argv:
        raise SystemExit(demo())
    results = {}
    for mode in host.MODES:
        results[mode] = test(host.program(mode), host.worker(mode))
        print(mode, results[mode], flush=True)
    (WORK / "controls.json").write_text(json.dumps(results, indent=2) + "\n")
