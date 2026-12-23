"""Drive the original script with real correlated service and result frames."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_chain import WORK, host, fixed, require
from reference_chain import PROFILES
from channel_bar import load, view, event, response, exchange, text
from cases_chain import tree, PATH


def begin(**options):
    v = view(PATH)
    msg = load(v, **options)
    msg["breadcrumbs"]["symbols"] = True
    return [msg, event(2, v=v)]


def symbols():
    root, free = tree()
    box = root["children"][0]
    draw, size = box["children"]
    out = []
    for i, (s, k, d, parent) in enumerate(
        [
            (root, "Module", 0, None),
            (box, "Struct", 1, 0),
            (draw, "Method", 2, 1),
            (size, "Method", 2, 1),
            (free, "Function", 0, None),
        ]
    ):
        out.append(
            dict(
                range=s["range"],
                id=f"id:{i}",
                name=s["name"],
                kind_name=k,
                kind=s["kind"],
                depth=d,
                parent_id=None if parent is None else f"id:{parent}",
                file=PATH,
                selection_range=s["selectionRange"],
            )
        )
    return out


def received(i=3, number=2, revision=0, **overrides):
    v = view(PATH, revision=revision)
    data = dict(
        ok=True,
        file=PATH,
        buffer_index=0,
        document_id=1,
        revision=revision,
        symbols=symbols(),
        total=5,
    )
    data.update(overrides)
    return event(i, "lsp:breadcrumb-result", v, request_id=number, result=data)


def move(i, y, col):
    v = view(PATH)
    v["window"]["cursor"].update(x=col, y=y, lsp_character=col)
    return event(i, "cursor:moved", v, x=col, y=y, lsp_character=col, window_id=1)


def check(vm):
    init, ready = begin()
    catalog, first = exchange(vm, [init, ready])
    require(
        "lsp:breadcrumb-result" not in catalog["events"] and "breadcrumb_requests" not in catalog,
        "private hook escaped",
    )
    require(
        first["breadcrumb_requests"]
        == [dict(buffer_index=0, document_id=1, revision=0, request_id=i) for i in [1, 2]],
        "activation",
    )
    orig = view(PATH)
    for grant in [load(orig), begin(enabled=False)[0], begin(show_symbols=False)[0]]:
        require("breadcrumb_requests" not in exchange(vm, [grant, ready])[-1], "unexpected lookup")
    flow = [init, ready, received(), response(3, 1, [1]), move(4, 2, 8), response(4, 1, [1, 2, 3])]
    header, body, call, root, query, bar = exchange(vm, flow)
    require(
        call["method"] == "SymbolChain"
        and call["params"] == dict(candidates=[[0, 0, 0, 0, 7, 1]], line=0, character=0),
        "initial candidates",
    )
    require(text(root).endswith(" paint"), "root label")
    require(
        query
        == dict(
            id=4,
            call=1,
            method="SymbolChain",
            params=dict(
                line=2,
                character=8,
                candidates=[[0, 0, 0, 0, 7, 1], [1, 1, 1, 4, 6, 5], [2, 2, 2, 8, 4, 9]],
            ),
        ),
        "method candidate projection",
    )
    require(text(bar).endswith(" paint  󰆼 Box  󰊕 draw"), "nested label")
    rows = bar["breadcrumb_bar"]["segments"]
    require(
        [s["current"] for s in rows if "current" in s] == [False, False, True]
        and all("action" not in s for s in rows),
        "selection metadata",
    )
    answered = exchange(
        vm, [init, ready, received(number=1), received(i=4), response(4, 1, [1]), received(i=5)]
    )
    require(
        "error" in answered[2] and text(answered[-2]) == text(root) and "error" in answered[-1],
        "replayed response",
    )
    error = received(ok=False, error="outside")
    require(text(exchange(vm, [init, ready, error])[-1]) == text(first), "error changed path")
    for key, bad in [("revision", 1), ("file", "bob.rs"), ("buffer_index", 2), ("document_id", 7)]:
        m = received()
        m["payload"]["result"][key] = bad
        require("error" in exchange(vm, [init, ready, m])[-1], "misbound " + key)
    for key in [[7], [1, 1], [False]]:
        replies = exchange(vm, [init, ready, received(), response(3, 1, key)])
        require("error" in replies[-1], "bad index accepted")
    # A full line of candidates must fit in a single worker reply.
    example = symbols()[0]
    count = 4096
    data = [dict(example, id=f"n:{n}") for n in range(count)]
    update = exchange(
        vm, [init, ready, received(symbols=data, total=count), response(3, 1, [count])]
    )
    require(
        len(update[-2]["params"]["candidates"]) == count
        and update[-1]["breadcrumb_bar"]["segments"][-1]["id"] == "symbol:n:4095",
        "candidate limit",
    )
    return dict(
        activation=first["breadcrumb_requests"],
        nested=bar["breadcrumb_bar"],
        helper=query,
        limit=count,
        revoked=3,
        misbound=4,
        replays=2,
        bad_indices=3,
        actions=0,
    )


if __name__ == "__main__":
    fixed()
    report = {}
    for m in PROFILES:
        report[m] = check(host.worker(m))
        print(m, "nested, stale, malformed and 4,096-candidate callbacks passed", flush=True)
    require(report["debug"] == report["release"], "worker result mismatch")
    (WORK / "channel.json").write_text(json.dumps(report, indent=2) + "\n")
