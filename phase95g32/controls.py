"""Inspect real committed state, then launch with fewer permissions or changed inputs."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from roundtrip import (
    ROOT,
    WORK,
    NAME,
    GRANT,
    SECOND,
    arguments,
    setup,
    save,
    reopen,
    session,
    sample,
    record,
)

sys.path.insert(0, str(ROOT / "phase95g30"))
from verify_combined import host
from live_ignored import relay
from terminal import configure, environment


def inspect(root, expected):
    raw = (root / "state.json").read_bytes()
    data = json.loads(raw)
    owners = data["owners"]
    latest = session.saved_session(root, True)
    assert latest["version"] == 2 and latest["panels"] == dict(panels=[], focused=None)
    for term in ("amber", SECOND, "light amber ink", "second cyan37 event"):
        assert term.encode() not in raw and term not in json.dumps(data, ensure_ascii=False)
    key = "exported_panel:" + str(root)
    if not expected:
        assert key not in owners["session_restore"]
        return
    sibling = owners["session_restore"][key]
    assert set(sibling) == {"command", "path", "line", "column", "stamp", "saved_at"}
    assert (
        sibling["command"] == GRANT
        and sibling["path"] == NAME
        and sibling["saved_at"] == latest["saved_at"]
    )
    assert (sibling["line"], sibling["column"]) == (1, 6)
    assert len(sibling["stamp"]) == 4 and all(
        type(x) == int and 0 <= x < 2**64 for x in sibling["stamp"]
    )


def journey(exe, vm, case, old=False):
    with tempfile.TemporaryDirectory(dir="/private/tmp", prefix="rp") as d:
        root = Path(d)
        c = sample(case, "light ", change=True)
        cfg = setup(root, c, vm)
        file = root / NAME
        if case == "multiple":
            file.write_text(file.read_text() + "another amber hit\n")
        if case == "inactive":
            file.write_text("first\nsecond cyan37 event\n")
            (root / "other.txt").write_text("light amber ink\n")
        save(root, exe, vm, c, cfg, "panel" if case == "no-save" else "both")
        inspect(root, case not in ("no-save", "multiple", "inactive"))
        if case in ("clear", "opt-out"):
            save(
                root,
                exe,
                vm,
                dict(c, close=case == "clear"),
                cfg,
                "panel" if case == "opt-out" else "both",
            )
            inspect(root, False)
        if case == "changed":
            file.write_text("first\nedited bytes\n")
        if case == "replaced":
            file.rename(root / "original")
            file.write_bytes((root / "original").read_bytes())
        if case in ("stamp", "command", "column", "saved_at"):
            state = root / "state.json"
            data = json.loads(state.read_bytes())
            data["owners"]["session_restore"]["exported_panel:" + str(root)][case] = (
                0 if case == "saved_at" else -1
            )
            state.write_text(json.dumps(data))
        if old:
            exe, vm = WORK / "previous-editor", WORK / "previous-worker"
        before = (root / "state.json").read_bytes()
        original = file.read_bytes()
        permission = case if case in ("session", "panel", "search") else "both"
        with tempfile.TemporaryDirectory(dir=WORK) as t:
            peer = Path(t)
            relay(peer, [None, None], vm, "observe")
            view = reopen(root, exe, peer / ".relay", c, cfg, case == "query", permission)
            requests = [json.loads(line)[1] for line in (peer / ".trace").read_text().splitlines()]
            assert sum(r.get("op") == "project_panel_restore" for r in requests) == int(
                case == "query"
            )
            if case != "query":
                assert not any("light amber ink" in json.dumps(r) for r in requests)
        if case == "query":
            assert view["rows"] == ["<root>/ink.txt:2:7: light amber ink"]
        assert view["active"] == NAME and view["cursor"] == "1:2"
        assert (root / "state.json").read_bytes() == before and file.read_bytes() == original
    return case


def test(exe, vm):
    return [
        journey(exe, vm, key)
        for key in (
            "query",
            "no-save",
            "multiple",
            "inactive",
            "clear",
            "opt-out",
            "session",
            "panel",
            "search",
            "changed",
            "replaced",
            "stamp",
            "command",
            "column",
            "saved_at",
        )
    ]


def demo():
    exe, vm = ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins"
    with tempfile.TemporaryDirectory(dir="/private/tmp", prefix="rp") as d:
        root = Path(d)
        c = sample("demo", "light ", change=True)
        cfg = setup(root, c, vm)
        save(root, exe, vm, c, cfg)
        inspect(root, True)
        configure(root, cfg, None)
        grant = "session" if "--session-only" in sys.argv else "both"
        return subprocess.run(
            [exe, *arguments(vm, False, c, grant)], cwd=root, env=environment(root)
        ).returncode


if __name__ == "__main__":
    if "--demo" in sys.argv:
        raise SystemExit(demo())
    results = {}
    for p in session.PROFILES:
        v = record(session.red(p), sample("query", "light ", change=True))
        assert v["rows"] == ["<root>/ink.txt:3:8: second cyan37 event"]
        results["rust-" + p] = v["rows"]
    for mode in host.MODES:
        results[mode] = test(host.program(mode), host.worker(mode))
        print(mode, len(results[mode]), "checks passed", flush=True)
    if "--previous" in sys.argv:
        results["G.31"] = [
            journey(host.program("release"), host.worker("release"), k, True)
            for k in ("session", "panel", "search")
        ]
    (WORK / "controls.json").write_text(json.dumps(results, indent=2) + "\n")
