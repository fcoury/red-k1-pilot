"""Drive the original guest across edits, overlapping replies, timers and selection."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_w import WORK, PROFILES, COMMAND, fixed
from verify_w import host, require
from channel_y import load
from channel_z import exchange, entry

CMD = dict(id=2, op="command", name=COMMAND)
CANCEL = dict(id=2, call=1, response=dict(ok=True, value=None))
DONE = dict(id=2, effects=[])


def reply(kind, seq, **fields):
    return dict(
        id=2, call=1, response=dict(ok=True, value=dict(kind=kind, seq=seq, handle=1, **fields))
    )


def result(seq, number, records, total=None):
    return reply(
        "result",
        seq,
        request_id=number,
        result=dict(ok=True, total=len(records) if total is None else total, symbols=records),
    )


def timer(seq, key):
    return reply("timer", seq, timer_id=key)


def query(seq, text, visible):
    return reply("query", seq, query=text, displayed_id=visible)


def choose(seq, number, index):
    return [
        reply("select", seq, request_id=number, index=index),
        dict(id=2, call=2, response=dict(ok=True, value=None)),
    ]


def check(vm):
    first = dict(entry(0), file="other.rs", name="same", id="root:0:same")
    second = dict(entry(1), name="same", id="root:1:same")
    hidden = dict(entry(2), kind=13, kind_name="Variable")
    a = [load(), CMD, result(0, 1, [first, second, hidden])]
    b = [*a, query(1, "s", 1), query(2, "sa", 1), timer(2, "w-1-2")]
    new = [*b, result(2, 2, [entry(3)])]
    output = exchange(vm, [*new, *choose(2, 2, 1)])
    opening = output[1]["params"]
    require(
        opening["workspace"] == dict(handle=1, request_id=1)
        and opening["busy"]
        and opening["items"] == []
        and opening["query"] == "",
        "startup",
    )
    old = output[2]["params"]
    require(
        old["status"] == "2 symbols"
        and len(old["items"]) == 2
        and not old["busy"]
        and old["items"][0]["detail"] == "other.rs:1:4",
        "kind filter",
    )
    for index, text in enumerate(["s", "sa"], 1):
        require(
            output[2 + index]
            == dict(
                id=2,
                call=1,
                method="WorkspaceQuery",
                params=dict(timer_id=f"w-1-{index}", handle=1, seq=index, query=text, delay_ms=100),
            ),
            "delay",
        )
    require(
        output[5]["params"]
        == dict(
            handle=1,
            seq=2,
            request_id=2,
            query="sa",
            busy=True,
            status="Searching workspace symbols",
        ),
        "search",
    )
    require(
        output[6]["params"]["request_id"] == 2
        and not output[6]["params"]["busy"]
        and output[7]["params"]["location"]["line"] == 3
        and output[-1] == DONE,
        "replacement",
    )
    for start in (a, b, new, [*new, query(3, "sam", 1)]):
        action, done = exchange(vm, [*start, *choose(0, 1, 1)])[-2:]
        require(
            action
            == dict(
                id=2,
                call=2,
                method="OpenLocation",
                params=dict(
                    location={
                        "line": 0,
                        "column": 3,
                        "path": "other.rs",
                        "column_encoding": "utf-16",
                    }
                ),
            )
            and done == DONE,
            "misrouted old choice",
        )
    for start in ([load(), CMD], a, b, [*a, query(1, "s", 1)]):
        require(exchange(vm, [*start, CANCEL])[-1] == DONE, "cancel")
    for bad in (
        timer(2, "w-1-1"),
        result(1, 1, []),
        query(2, "s", 1),
        query(3, "s", 9),
        dict(query(3, "s", 1), call=2),
        choose(2, 2, 1)[0],
        choose(2, 1, 3)[0],
    ):
        failure = exchange(vm, [*b, bad])[-1]
        require(
            failure.get("error") == "Plugin command failed" and "method" not in failure,
            "bad continuation",
        )
    denied = reply("result", 0, request_id=1, result=dict(ok=False, error="Offline"))
    p = exchange(vm, [load(), CMD, denied, CANCEL])[2]["params"]
    require(
        p["items"] == []
        and not p["busy"]
        and p["status"] == "Workspace symbols unavailable: Offline",
        "failure",
    )
    sizes = []
    for n in (64, 65, 135, 4097):
        records = [entry(i) if i % 3 else hidden for i in range(min(4096, n))]
        ticks = (
            [] if n <= 64 else [timer(0, f"b-1-0-{i//64+1}") for i in range(0, len(records), 64)]
        )
        updates = exchange(vm, [load(), CMD, result(0, 1, records, n), *ticks, CANCEL])[2:-1]
        require(len(updates) == len(ticks) + 1, "lost update")
        offset = 0
        for i, update in enumerate(updates):
            params = update["params"]
            require(
                params["offset"] == offset and params["busy"] == (i < len(ticks)), "batch order"
            )
            offset += len(params["items"])
        require(offset == sum(i % 3 != 0 for i in range(len(records))), "eligible symbol count")
        sizes.append(dict(received=n, shown=offset, status=updates[-1]["params"]["status"]))
    require("type to narrow" in sizes[-1]["status"], "missing truncation notice")
    return dict(counts=sizes, cancellations=4, invalid=7, displayed_selections=4, debounce_ms=100)


if __name__ == "__main__":
    fixed()
    results = {}
    for mode in PROFILES:
        results[mode] = check(host.worker(mode))
        print(mode, "workspace timers, filtering, selection and stale callback probes passed")
    require(results["debug"] == results["release"], "VM differences")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
