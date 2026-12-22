"""Compare the unchanged Lua handler with Red's supervised request fixture."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_r import PLUGIN, case
from reference_r import WORK, PROFILES, red, environment, encode, snapshot, fixed
from verify_r import host, require
from wire import run

NAMES = [
    "resumed",
    "explicit",
    "empty",
    "unsupported",
    "stale",
    "v1",
    "v2",
    "skipped",
    "unavailable",
]


def scenario(name, root):
    flags = dict(
        startup_file_count=2 if name == "explicit" else 0,
        startup_session_resumed=name == "resumed",
        cwd=str(root),
    )
    version = {"v1": 1, "unsupported": 99, "empty": 0}.get(name, 2)
    saved = snapshot(root, case(name, version=version, stale=name == "stale"))
    result = dict(
        restored=name != "unavailable", opened_files=["a.txt"], skipped_files=[], warnings=[]
    )
    if name == "skipped":
        result["skipped_files"] = [dict(path="b.txt", reason="missing")]
    if name == "unavailable":
        result.update(opened_files=[], warnings=["No files"])
    return flags, saved, result


def oracle(mode, root, name):
    flags, saved, result = scenario(name, root)
    steps = []
    for key in ("startup_session_resumed", "startup_file_count"):
        steps.append(dict(reply="GetConfig", value={"value": flags[key]}))
        if flags[key]:
            break
    else:
        steps.append(dict(reply="GetStorage", value={"value": saved}))
        if saved and saved["version"] in (1, 2):
            steps.append(dict(reply="GetConfig", value={"value": flags["cwd"]}))
            if saved["cwd"] == flags["cwd"]:
                steps.append(dict(reply="RestoreEditorState", value=result))
    fixture = dict(defer=["GetConfig", "GetStorage", "RestoreEditorState"], steps=steps)
    (root / "input.json").write_bytes(encode(fixture))
    proc = subprocess.run(
        [red(mode), "plugin", "try", PLUGIN.name, "--fixture", "input.json", "--json"],
        env=environment(root),
        cwd=root,
        capture_output=True,
        check=True,
        timeout=12,
    )
    data = json.loads(proc.stdout)["data"]
    require(not data["pending"], "unanswered original request")
    return data["calls"]


def load(flags):
    return dict(
        id=1,
        op="load",
        language="lua",
        source=PLUGIN.read_text(),
        owner="session_restore",
        config=flags,
    )


READY = dict(id=2, op="event", name="editor:ready", payload={})


def reply(n, value):
    return dict(id=2, call=n, response=dict(ok=True, value=value))


def worker(vm, root, name, expected):
    flags, saved, result = scenario(name, root)
    msgs = [load(flags), READY]
    requests = []
    for action in expected:
        if action == "GetConfig":
            continue  # Served from the K1 launch snapshot.
        if action == "log":
            continue
        call = len(requests) + 1
        requests.append(dict(id=2, call=call, method=action, params={"key": "latest"}))
        msgs.append(reply(call, {"value": saved} if action == "GetStorage" else result))
    first, *actual = run(vm, msgs)
    require(first["events"] == ["editor:ready"] and first["before_exit"], "wrong subscriptions")
    require(actual[:-1] == requests, name + " request order")
    effects = actual[-1]["effects"]
    require(
        [e[0] for e in effects] == ["PrintWarning"] * expected.count("log"), str((name, effects))
    )


def isolation(vm, root):
    flags, saved, result = scenario("v2", root)
    init = load(flags)
    for field, value in [("id", 3), ("call", 4)]:
        response = reply(1, {"value": saved})
        response[field] = value
        out = run(vm, [init, READY, response])
        require(
            len(out) == 3 and out[-1]["effects"] == [["ListenerFailed", ""]], "uncorrelated state"
        )
    denied = dict(id=2, call=2, response=dict(ok=False, error="Restore denied"))
    out = run(vm, [init, READY, reply(1, {"value": saved}), denied])
    require(out[-1]["effects"] == [["PrintWarning", "Restore denied"]], "lost restore error")
    for field in ["saved.buffers[1].path='other.txt'", "saved.cwd='/changed'", "saved.version=1"]:
        bad = dict(
            init,
            source=init["source"].replace(
                "local result, err =", field + "\n    local result, err ="
            ),
        )
        out = run(vm, [bad, READY, reply(1, {"value": saved})])
        require(
            len(out) == 3 and out[-1]["effects"] == [["ListenerFailed", ""]], "substituted snapshot"
        )
    # The same code cannot open a second restore stream on an unrelated event.
    other = dict(init, source=init["source"].replace("editor:ready", "file:saved"))
    out = run(vm, [other, dict(READY, name="file:saved")])
    require(
        len(out) == 2 and out[-1]["effects"] == [["ListenerFailed", ""]], "unexpected listener read"
    )


if __name__ == "__main__":
    fixed()
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        p = Path(d)
        (p / PLUGIN.name).write_bytes(PLUGIN.read_bytes())
        expected, repeated = [{n: oracle(m, p, n) for n in NAMES} for m in PROFILES]
        require(
            expected == repeated
            and "GetStorage" not in expected["explicit"]
            and expected["v1"][-1] == "RestoreEditorState",
            "inconsistent Red replies",
        )
        for mode in PROFILES:
            vm = host.worker(mode)
            for name in NAMES:
                worker(vm, p, name, expected[name])
            isolation(vm, p)
            print(mode, len(NAMES), "unchanged ready paths and isolation checks passed")
    (WORK / "channel.json").write_text(json.dumps(expected, indent=2) + "\n")
