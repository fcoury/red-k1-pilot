"""Probe the unchanged Lua guest and its command, picker and selection callbacks."""

from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_y import WORK, PLUGIN, PROFILES, fixed
from cases_y import span
from verify_y import host, require
from wire import run


def load(**icons):
    return dict(
        id=1,
        op="load",
        language="lua",
        source=PLUGIN.read_text(),
        owner="lsp_symbols",
        symbols=dict({"enabled": True, "overrides": {}}, **icons),
    )


def answer(call, value):
    return dict(id=2, call=call, response=dict(ok=True, value=value))


def check(vm):
    cmd = dict(id=2, op="command", name="LspDocumentSymbols")
    request = dict(id=2, call=1, method="DocumentSymbols", params={})
    done = dict(id=2, effects=[])

    def entry(i):
        return dict(
            file="sample.rs",
            name="foo",
            id=f"root:{i}:foo",
            parent_id=None,
            depth=0,
            kind=12,
            kind_name="Function",
            detail=None,
            range=span(i, 0),
            selection_range=span(i, 4),
        )

    symbols = [entry(0), entry(1)]
    result = answer(
        1,
        dict(
            ok=True,
            document_id=1,
            buffer_index=0,
            file="sample.rs",
            revision=0,
            total=2,
            symbols=symbols,
        ),
    )
    first = [load(), cmd, result]
    init, query, picker, jump, end = run(vm, [*first, answer(2, 2), answer(3, None)])
    require(
        [c["name"] for c in init["commands"]]
        == ["LspDocumentSymbols", "LspReferences", "LspWorkspaceSymbols"],
        "catalog",
    )
    require(
        query == request and picker["method"] == "OpenPicker" and picker["call"] == 2, "bad request"
    )
    rows = picker["params"]["items"]
    require(
        len(rows) == 2
        and rows[1]
        == dict(
            id="symbol:Function:sample.rs:1:4:foo",
            label="foo",
            detail="2:5",
            preview=dict(path="sample.rs", line=1, column=4),
            symbol=dict(id="root:1:foo", kind="Function"),
        ),
        "picker identity or private fields",
    )
    require(
        jump
        == dict(
            id=2,
            call=3,
            method="OpenLocation",
            params=dict(
                location=dict(path="sample.rs", line=1, column=4, column_encoding="utf-16")
            ),
        )
        and end == done,
        "wrong jump",
    )
    for settings, icon in [
        (dict(enabled=False), ""),
        (dict(overrides=dict(function="fn")), "fn"),
        (dict(overrides=dict(function="")), ""),
    ]:
        _, _, p, last = run(vm, [load(**settings), cmd, result, answer(2, None)])
        require(
            p["params"]["items"][0]["symbol"]["icon"] == icon and last == done, "icon or cancel"
        )
    empty = run(vm, [load(), cmd, answer(1, dict(ok=True, total=0, symbols=[]))])[-1]
    require(
        empty == dict(id=2, effects=[["PrintWarning", "No document symbols found"]]),
        "empty warning",
    )
    denied = run(
        vm, [load(), cmd, dict(id=2, call=1, response=dict(ok=False, error="Not granted"))]
    )[-1]
    require(
        denied == dict(id=2, effects=[["Print", "Document symbols unavailable: Not granted"]]),
        "denial",
    )
    for bad in [dict(result, id=3), dict(result, call=2)]:
        invalid = run(vm, [load(), cmd, bad])[-1]
        require(
            invalid.get("error") == "Plugin command failed" and "method" not in invalid,
            "foreign response",
        )
    for reply in [answer(2, 3), answer(2, 0), answer(2, dict(index=1, query="", action="other"))]:
        invalid = run(vm, [*first, reply])[-1]
        require(
            invalid.get("error") == "Plugin command failed" and "method" not in invalid,
            "forged row",
        )
    return [
        "commands",
        "request",
        "opaque-data",
        "duplicate-label",
        "icon-disabled",
        "override",
        "hide",
        "escape",
        "empty",
        "error",
        "wrong-request",
        "wrong-call",
        "past-end",
        "zero",
        "unregistered-action",
    ]


if __name__ == "__main__":
    fixed()
    results = {}
    for mode in PROFILES:
        results[mode] = check(host.worker(mode))
        print(mode, len(results[mode]), "symbol guest probes passed")
    (WORK / "channel.json").write_text(json.dumps(results, indent=2) + "\n")
