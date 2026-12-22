"""Check the nested service envelopes with controlled coordinator responses."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_e import host, require
from reference_e import TEMPLATES
from wire import run


def load(source):
    return dict(id=1, op="load", language="lua", owner="test", source=source)


def event(i, name, **payload):
    return dict(id=i, op="event", name=name, payload=payload)


def reply(i, call, value):
    return dict(id=i, call=call, response=dict(ok=True, value=value))


def frame(i, call, method, **params):
    return dict(id=i, call=call, method=method, params=params)


def test(exe):
    debounce = load((TEMPLATES / "debounce.lua").read_text())
    first = event(2, "cursor:moved", mode="Insert")
    again = event(3, "cursor:moved", mode="Normal")
    timer = frame(2, 1, "SetTimeout", delay_ms=40)
    init, *out = run(
        exe,
        [
            debounce,
            first,
            reply(2, 1, "t1"),
            again,
            reply(3, 1, None),
            reply(3, 2, "t2"),
            event(4, "timeout:callback", timer_id="t1"),
            event(5, "timeout:callback", timer_id="t2"),
            event(6, "timeout:callback", timer_id="t2"),
        ],
    )
    require(init["events"] == ["cursor:moved"], "wrong subscriptions")
    require(
        out
        == [
            timer,
            dict(id=2, effects=[]),
            frame(3, 1, "CancelTimeout", timer_id="t1"),
            frame(3, 2, "SetTimeout", delay_ms=40),
            dict(id=3, effects=[]),
            dict(id=4, effects=[]),
            dict(id=5, effects=[["Print", "Cursor mode Normal"]]),
            dict(id=6, effects=[]),
        ],
        "debounce sequence " + str(out),
    )
    job = load((TEMPLATES / "process.lua").read_text())
    cmd = dict(id=2, op="command", name="GitVersion")
    start = frame(2, 1, "SpawnProcess", command="git", args=["--version"])
    line = event(3, "process:p1", process_id="p1", type="stdout", line="fixture git")
    exited = event(4, "process:p1", process_id="p1", type="exit", code=0)
    _, *out = run(exe, [job, cmd, reply(2, 1, "p1"), line, exited, dict(line, id=5)])
    require(
        out
        == [
            start,
            dict(id=2, effects=[]),
            dict(id=3, effects=[["Print", "fixture git"]]),
            dict(id=4, effects=[]),
            dict(id=5, effects=[]),
        ],
        "process identity or cleanup " + str(out),
    )
    _, *out = run(
        exe,
        [
            job,
            cmd,
            reply(2, 1, "p1"),
            dict(cmd, id=3),
            reply(3, 1, None),
            reply(3, 2, "p2"),
            dict(line, id=4),
            event(5, "process:p2", type="stdout", process_id="p2", line="live"),
        ],
    )
    require(
        out[2] == frame(3, 1, "KillProcess", process_id="p1")
        and out[-2]["effects"] == []
        and out[-1]["effects"] == [["Print", "live"]],
        "stopped process",
    )
    for stale in [reply(2, 2, "p1"), reply(9, 1, "p1")]:
        _, ask, answer = run(exe, [job, cmd, stale])
        require(
            ask == start and answer.get("error") == "Plugin command failed", "stale process reply"
        )


if __name__ == "__main__":
    for mode in ["debug", "release"]:
        test(host.worker(mode))
        print(mode, "original debounce and process templates, stale replies and cleanup passed")
