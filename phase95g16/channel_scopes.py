"""Validate two independently correlated symbol deliveries over the worker stream."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_scopes import WORK, host, fixed, require
from reference_scopes import PROFILES, FIRST, OTHER
from channel_chain import symbols, view, event, response, exchange, load
from channel_panes import labels, pair


def projection(shared=False, allowed=None):
    a = view(FIRST, win=0)
    b = view(FIRST if shared else OTHER, index=0 if shared else 1, win=7)
    if shared:
        b["window"]["cursor"].update(x=8, y=2, lsp_character=8)
    auth = ([0] if shared else [0, 1]) if allowed is None else allowed
    return dict(pair(a, b), symbol_buffers=auth)


def begin(v, **settings):
    msg = load(v, **settings)
    msg["breadcrumbs"].update(split=True, split_symbols=True, symbols=True)
    return [msg, event(2, v=v)]


def answer(v, i, number, index, **changes):
    sym = symbols()
    file = OTHER if index else FIRST
    if index:
        for s in sym:
            s["file"] = file
        sym[0]["name"] = "scale"
    data = dict(
        ok=True,
        file=file,
        buffer_index=index,
        document_id=index + 1,
        revision=0,
        symbols=sym,
        total=len(sym),
    )
    data.update(changes)
    return event(i, "lsp:breadcrumb-result", v, request_id=number, result=data)


def check(vm):
    v = projection()
    init = begin(v)
    ready = exchange(vm, init)[-1]
    ids = [(r["buffer_index"], r["request_id"]) for r in ready["breadcrumb_requests"]]
    require(ids == [(0, 1), (1, 2), (0, 3), (1, 4)], "activation order")
    checked = []
    for first in (0, 1):
        second = 1 - first
        replies = exchange(
            vm,
            [
                *init,
                answer(v, 3, 3 + first, first),
                response(3, 1, [1]),
                answer(v, 4, 3 + second, second),
                response(4, 1, [1]),
                response(4, 2, [1]),
            ],
        )
        require(
            labels(replies[-4])[first][2].endswith(" scale" if first else " paint"),
            "first delivery",
        )
        outcome = labels(replies[-1])
        require(
            outcome[0][2].endswith(" paint") and outcome[1][2].endswith(" scale"), "paired delivery"
        )
        checked.append(outcome)
    same = projection(True)
    replies = exchange(
        vm, [*begin(same), answer(same, 3, 2, 0), response(3, 1, [1]), response(3, 2, [1, 2, 3])]
    )
    require(len(replies[1]["breadcrumb_requests"]) == 2, "shared duplicate request")
    trails = labels(replies[-1])
    require(trails[0][2].endswith(" paint") and trails[1][2].endswith(" draw"), "shared cursor")
    for allowed in ([], [1], [0]):
        msg = exchange(vm, begin(projection(allowed=allowed)))[-1]
        require(
            "error" not in msg
            and [r["buffer_index"] for r in msg.get("breadcrumb_requests", [])] == allowed * 2,
            "wrong document",
        )
    for option in [dict(enabled=False), dict(show_symbols=False)]:
        require(
            "breadcrumb_requests" not in exchange(vm, begin(v, **option))[-1], "disabled request"
        )
    for bad in [[0, 0], [0, 1, 2], [2], [True], None, "0"]:
        require(
            "error" in exchange(vm, [begin(projection() | dict(symbol_buffers=bad))[0]])[0],
            "bad symbol grant",
        )
    for key in ["split_symbols", "symbols", "split", "symbol_buffers"]:
        msg = begin(v)[0]
        del msg["breadcrumbs"][key]
        require("error" in exchange(vm, [msg])[0], "incomplete grant")
    for bad in [
        answer(v, 3, 1, 0),
        answer(v, 3, 3, 1),
        answer(v, 3, 4, 0),
        answer(v, 3, 4, 1, revision=2),
        answer(v, 3, 4, 1, file=FIRST),
        answer(v, 3, 4, 1, document_id=1),
    ]:
        require("error" in exchange(vm, [*init, bad])[-1], "misbound callback")
    error = answer(v, 3, 4, 1, ok=False, error="private")
    replies = exchange(
        vm, [*init, error, answer(v, 4, 3, 0), response(4, 1, [1]), answer(v, 5, 3, 0)]
    )
    require(
        labels(replies[-2])[0][2].endswith(" paint") and "error" in replies[-1],
        "error isolation or replay",
    )
    return dict(activation=ids, orders=checked, shared=trails, denied=17)


if __name__ == "__main__":
    fixed()
    result = {}
    for mode in PROFILES:
        result[mode] = check(host.worker(mode))
        print(
            mode, "both reply orders, shared views, grants, errors and replays passed", flush=True
        )
    require(result["debug"] == result["release"], "worker drift")
    (WORK / "channel.json").write_text(json.dumps(result, indent=2) + "\n")
