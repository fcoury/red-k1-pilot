"""Exercise Red's unchanged Lua batch loop through actual correlated worker frames."""

from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_z import WORK, PROFILES, fixed
from verify_z import host, require
from channel_y import load, answer
from wire import frame, environment


def exchange(vm, messages):
    # Feed the transcript from a file. A single large write to a pipe can
    # block a test driver while the worker is flushing its earlier reply.
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        path = Path(d) / "transcript"
        path.write_bytes(b"".join(map(frame, messages)))
        with path.open("rb") as f:
            data = subprocess.run(
                [vm],
                cwd=d,
                env=environment(Path(d)),
                stdin=f,
                capture_output=True,
                check=True,
                timeout=25,
            )
    stream = BytesIO(data.stdout)
    replies = []
    while header := stream.readline():
        length = int(header.split(b":")[1])
        require(stream.readline() == b"\r\n" and length <= 512 * 1024, "bad response frame")
        replies.append(json.loads(stream.read(length)))
    return replies


def entry(i):
    point = dict(line=i, character=3)
    pos = dict(start=point, end=point)
    return dict(
        name=f"item{i:04d}",
        id=f"root:{i}:item{i:04d}",
        parent_id=None,
        depth=0,
        file="sample.rs",
        kind_name="Function",
        kind=12,
        detail="fn()",
        selection_range=pos,
        range=pos,
    )


def start(total):
    return [
        load(),
        dict(id=2, op="command", name="LspDocumentSymbols"),
        answer(1, dict(ok=True, total=total, symbols=[entry(i) for i in range(min(total, 4096))])),
    ]


def tick(offset):
    return dict(handle=1, offset=offset, timer_id=f"s-1-{offset//64+1}")


def check(vm):
    results = {}
    for n in (64, 65, 128, 129, 513, 4096, 4097):
        count = min(n, 4096)
        inputs = start(n)
        ticks = range(0, count, 64) if n > 64 else []
        inputs += [answer(2, tick(i)) for i in ticks]
        inputs.extend([answer(2, count), answer(3, None)])
        output = exchange(vm, inputs)
        require(len(output) == len(inputs), "lost reply")
        catalog, query, initial, *updates, jump, done = output
        require(query == dict(id=2, call=1, method="DocumentSymbols", params={}), "symbol call")
        require(initial["method"] == "OpenPicker" and initial["call"] == 2, "no picker")
        params = initial["params"]
        rows = params["items"]
        statuses = [params["status"]]
        if n <= 64:
            require(
                "batch" not in params and len(rows) == n and statuses == [f"{n} symbols"],
                "small path",
            )
        else:
            require(
                params["batch"] == dict(handle=1, timer_id="s-1-1")
                and not rows
                and statuses == [f"Loading 0/{count} symbols"],
                "initial state",
            )
        for i, update in zip(ticks, updates, strict=True):
            piece = update["params"]["items"]
            end = min(i + 64, count)
            status = f"{end} symbols"
            expected = dict(tick(i), items=piece)
            if end < count:
                status = f"Loading {end}/{count} symbols"
                expected["next_timer_id"] = tick(end)["timer_id"]
            elif n > count:
                status += f" (results truncated: first {count} of {n})"
            expected["status"] = status
            require(
                len(piece) == end - i
                and update == dict(id=2, call=2, method="UpdatePickerItems", params=expected),
                "batch frame",
            )
            statuses.append(status)
            rows.extend(piece)
        require(
            [r["label"] for r in rows] == [f"item{i:04d}" for i in range(count)],
            "missing or reordered rows",
        )
        require(
            jump
            == dict(
                id=2,
                call=3,
                method="OpenLocation",
                params={
                    "location": {
                        "path": "sample.rs",
                        "line": count - 1,
                        "column": 3,
                        "column_encoding": "utf-16",
                    }
                },
            )
            and done == dict(id=2, effects=[]),
            "selection",
        )
        results[str(n)] = dict(rows=count, batches=len(updates), statuses=statuses)
    initial = start(129)
    for i in (0, 64, 128):
        inputs = initial + [answer(2, tick(j)) for j in range(0, i, 64)]
        cancelled = exchange(vm, inputs + [answer(2, None)])
        require(cancelled[-1] == dict(id=2, effects=[]), "timer survived dismissal")
    bad = [
        dict(tick(0), handle=2),
        dict(tick(0), offset=64),
        dict(tick(0), timer_id="s-1-2"),
        dict(tick(0), extra=True),
        1,
    ]
    for value in bad:
        out = exchange(vm, [*initial, answer(2, value)])
        require(out[-1].get("error") == "Plugin command failed", "invalid continuation")
    for msg in (
        dict(answer(2, tick(0)), id=3),
        answer(3, tick(0)),
        answer(2, 65),
        answer(2, tick(0)),
    ):
        out = exchange(vm, [*initial, answer(2, tick(0)), msg])
        require(out[-1].get("error") == "Plugin command failed", "replay or future choice")
    chosen = exchange(vm, [*initial, answer(2, tick(0)), answer(2, 11), answer(3, None)])
    require(
        chosen[-2]["params"]["location"]["line"] == 10 and chosen[-1] == dict(id=2, effects=[]),
        "early choice",
    )
    return dict(sizes=results, cancel=3, invalid=9, partial=1)


if __name__ == "__main__":
    fixed()
    results = {}
    for mode in PROFILES:
        results[mode] = check(host.worker(mode))
        print(mode, "20 worker checks passed", flush=True)
    require(results["debug"] == results["release"], "profile difference")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
