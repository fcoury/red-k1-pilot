"""Exercise the original reference picker on the private host channel."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_refs import host, fixed, require
from reference_refs import WORK, PROFILES, COMMAND
from channel_y import load, answer
from channel_z import exchange
from cases_y import span


def event(kind, **fields):
    return answer(1, dict(kind=kind, handle=1, seq=0, **fields))


def entry(line, file="sample.rs"):
    return dict(file=file, range=span(line, 3))


def start(entries, total=None):
    payload = dict(
        ok=True,
        file="sample.rs",
        position=dict(line=0, character=0),
        references=entries,
        total=len(entries) if total is None else total,
    )
    return [
        load(),
        dict(id=2, op="command", name=COMMAND),
        event("result", request_id=1, result=payload),
    ]


def check(vm):
    receipts = {}
    cancel = answer(1, None)
    done = dict(id=2, effects=[])
    for n in (0, 1, 2, 3, 64, 65, 129, 4096, 4097):
        limit = min(n, 4096)
        inputs = start([entry(i) for i in range(limit)], n)
        if n < 3:
            inputs.append(answer(1, True))
            if n == 2:
                inputs.append(answer(2, None))
        else:
            if n > 64:
                inputs.extend(
                    event("timer", timer_id=f"b-1-0-{i+1}") for i in range((limit + 63) // 64)
                )
            inputs.extend([event("select", request_id=1, index=limit - 1), answer(2, None)])
        out = exchange(vm, inputs)
        require(out[1]["params"]["references"] == dict(handle=1, request_id=1), "opening")
        if n < 3:
            require(
                out[2]["method"] == "ReferenceDone" and out[2]["params"]["jump"] == (n == 2),
                "automatic outcome",
            )
        else:
            received = []
            for update in out[2:-2]:
                p = update["params"]
                require(
                    update["method"] == "UpdatePickerItems" and p["offset"] == len(received),
                    "offset",
                )
                received.extend(i["preview"]["line"] for i in p["items"])
            require(
                received == list(range(1, limit)) and not p["busy"],
                "current location or chunk order",
            )
            require(("truncated" in p["status"]) == (n > limit), "notice")
        if n >= 2:
            require(
                out[-1] == done
                and out[-2]
                == dict(
                    id=2,
                    call=2,
                    method="OpenLocation",
                    params=dict(
                        location=dict(
                            path="sample.rs", line=limit - 1, column=3, column_encoding="utf-16"
                        )
                    ),
                ),
                "navigation",
            )
        else:
            require("No references found" in str(out[-1]), "missing warning")
        receipts[n] = len(out)
    inputs = start([entry(0)] * 64 + [entry(0, "other.rs")])
    sent = inputs + [event("timer", timer_id="b-1-0-1"), event("timer", timer_id="b-1-0-2")]
    batch = exchange(vm, sent + [cancel])
    require(
        batch[3]["params"]["items"] == []
        and batch[4]["params"]["status"] == "1 references"
        and batch[-1] == done,
        "filtered batch",
    )
    require(exchange(vm, inputs[:2] + [cancel])[-1] == done, "cancel before response")
    require(exchange(vm, inputs + [cancel])[-1] == done, "cancel during batch")
    changes = [dict(handle=2), dict(request_id=0), dict(seq=1)]
    for changeset in changes:
        attempt = start([entry(0)])
        attempt[-1]["response"]["value"].update(changeset)
        require("error" in exchange(vm, attempt)[-1], "accepted foreign result")
    return dict(frames=receipts, filtered_batch=True, cancellations=2, rejected=len(changes))


if __name__ == "__main__":
    fixed()
    checks = {}
    for mode in PROFILES:
        checks[mode] = check(host.worker(mode))
        print(mode, checks[mode], flush=True)
    (WORK / "channel.json").write_text(json.dumps(checks, indent=2) + "\n")
