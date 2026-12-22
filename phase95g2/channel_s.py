"""Deliver the same notification sequences to the Rust fixture and both guest workers."""

from pathlib import Path
import json
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_s import WORK, PROFILES, PLUGIN, red, environment, fixed
from reference_g import original
from verify_s import host, require
from wire import run

H = ("search:highlighted", dict(source="CommitSearch", term="雪", direction="Forward"))
C = ("search:cleared", dict(term="雪"))
I = ("mode:changed", dict(to="Insert"))
NORMAL = ("mode:changed", dict(to="Normal"))


def move(cause, mode="Normal"):
    return "cursor:moved", dict(mode=mode, cause=cause)


M = move("MoveDown")
JOURNEYS = {
    "ordinary": [H, M, M],
    "insert": [H, I, M],
    "preclear": [H, C, I, M],
    "no-search": [I, M, NORMAL],
    "draft": [H, move("SearchInput", "Search"), NORMAL],
    "select": [H, move("Select", "Select"), M],
    "repeat-clear": [H, M, H, I],
    "switch": [H, move("NextBuffer")],
    **{
        cause: [H, move(cause), M]
        for cause in (
            "CommitSearch",
            "FindNext",
            "FindPrevious",
            "RepeatSearch",
            "RepeatSearchOpposite",
            "SearchWordUnderCursor",
        )
    },
}


def rust(mode):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / PLUGIN.name).write_bytes(PLUGIN.read_bytes())
        folder = root / "cool_search/tests"
        folder.mkdir(parents=True)
        (folder / "editor.lua").write_bytes(
            (PLUGIN.parent / "cool_search/tests/editor.lua").read_bytes()
        )
        result = subprocess.run(
            [red(mode), "plugin", "test", PLUGIN.name, "--json"],
            cwd=root,
            env=environment(root),
            capture_output=True,
            timeout=15,
            check=True,
        )
        require(json.loads(result.stdout)["data"]["passed"] == 1, "original script failed")
        calls = {}
        for name, steps in JOURNEYS.items():
            seen = []
            for i in range(len(steps)):
                trial = original(
                    root,
                    mode,
                    PLUGIN.name,
                    "",
                    steps=[dict(event=e, payload=v) for e, v in steps[: i + 1]],
                    files={"a.txt": "a\n"},
                )
                events = trial["calls"]
                require(
                    all(k == "ClearSearchHighlight" for k in events), "unexpected host operation"
                )
                if len(events) != len(seen):
                    require(len(events) == len(seen) + 1, "unexpected call count")
                    seen.append(i)
            calls[name] = seen
        return calls


LOAD = dict(id=1, op="load", owner="cool_search", source=PLUGIN.read_text(), language="lua")


def check(worker, expected):
    for name, steps in JOURNEYS.items():
        messages = [LOAD]
        replies = []
        for i, (event, value) in enumerate(steps):
            messages.append(dict(id=i + 2, op="event", name=event, payload=value))
            if i in expected[name]:
                replies.append(dict(id=i + 2, call=1, method="ClearSearchHighlight", params={}))
                messages.append(dict(id=i + 2, call=1, response=dict(ok=True, value=None)))
            replies.append(dict(id=i + 2, effects=[]))
        first, *actual = run(worker, messages)
        require(
            sorted(first["events"])
            == ["cursor:moved", "mode:changed", "search:cleared", "search:highlighted"],
            "registration",
        )
        require(actual == replies, name + " event delivery")
    for response in [dict(id=2, call=1), dict(id=3, call=2), dict(id=3, call=1, other=9)]:
        values = run(
            worker,
            [
                LOAD,
                dict(id=2, op="event", name=H[0], payload=H[1]),
                dict(id=3, op="event", name=M[0], payload=M[1]),
                dict(response, response=dict(ok=True, value=None)),
            ],
        )
        require(values[-1] == dict(id=3, effects=[["ListenerFailed", ""]]), "uncorrelated reply")


if __name__ == "__main__":
    fixed()
    results = [rust(mode) for mode in PROFILES]
    require(results[0] == results[1] and results[0]["ordinary"] == [1], "uncertain Rust trace")
    for mode in PROFILES:
        check(host.worker(mode), results[0])
        print(mode, len(JOURNEYS), "search event sequences and stale replies passed")
    (WORK / "channel.json").write_text(json.dumps(results[0], indent=2) + "\n")
