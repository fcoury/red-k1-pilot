"""Prove the unchanged guest sees ordinary query replacement, never a history action."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_recall import WORK, host, fixed, require
from reference_recall import PROFILES
from channel_split import row, load, event, value, exchange, BINDINGS


def check(vm):
    current = dict(load(), project_open=True, project_root="/project")
    begin = [
        current,
        dict(id=2, op="command", name="ProjectSearch"),
        value(dict(value={"/project": ["private"]}), 1),
        value(dict(value=None), 2),
    ]
    start = [
        *begin,
        event("query", query="draft"),
        event("query", 2, query="abc"),
        event("timer", 2, timer_id="p-1-2"),
    ]
    hit = dict(
        items=[row(1)],
        total=1,
        preview_enabled=True,
        error="",
        truncated=False,
        generation=0,
        root="/project",
    )
    done = [*start, event("result", 2, request_id=1, result=hit)]
    select = dict(kind="select", handle=1, seq=2, request_id=1, index=1, row_id=row(1)["id"])
    replies = exchange(vm, [*done, value(select)])
    require("actions" not in replies[3]["params"], "unexpected guest bindings")
    require(
        replies[5]["params"]
        == dict(
            handle=1, seq=2, query="abc", timer_id="p-1-2", delay_ms=100, status="Searching (0/500)"
        ),
        "wrong replacement",
    )
    require(replies[-1]["project_open"]["history_query"] == "abc", "old draft selected")
    both = [dict(current, project_split=True), *done[1:]]
    resume = [*both, event("query", 3, query="draft"), event("query", 4, query="")]
    restored = exchange(vm, [*resume, value(None)])
    require(restored[3]["params"]["actions"] == BINDINGS, "widened guest actions")
    require(
        restored[-2]["params"]
        == dict(handle=1, seq=4, query="", delay_ms=0, status="Type to search"),
        "uncancelled timer",
    )
    require(restored[-1] == dict(id=2, effects=[]), "changed history on cancellation")
    bad = [
        [*resume, value(select)],
        [*done, event("query", 2, query="new")],
        [*start, event("timer", 1, timer_id="p-1-1")],
        [*done, event("query", 3, query="q", history=True)],
    ]
    for key in ("history_back", "history_forward"):
        bad.extend([[*both, value(dict(select, action=key))], [*begin, event(key, query="abc")]])
    for i, transcript in enumerate(bad):
        out = exchange(vm, transcript)
        require(
            len(out) == len(transcript)
            and out[-1].get("error") == "Plugin command failed"
            and not out[-1].get("effects")
            and "project_open" not in out[-1],
            f"accepted invalid recall {i}",
        )
    return dict(invalid=len(bad), replaced=True, cancelled=True, selected=True)


if __name__ == "__main__":
    fixed()
    checks = {mode: check(host.worker(mode)) for mode in PROFILES}
    require(checks["debug"] == checks["release"], "profiles disagree")
    (WORK / "channel.json").write_text(json.dumps(checks, indent=2) + "\n")
    print("Both profiles", checks["release"])
