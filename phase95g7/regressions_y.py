"""Compare extra Rust and K1 journeys through the original outline callback."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_y import (
    WORK,
    PROFILES,
    fixed,
    original,
    record,
    compare,
    red,
    opened,
    respond,
    invoke,
)
from cases_y import DOC, case, symbol, flat, tree, functions, span
from verify_y import host, verify


def more():
    yield case("down-up", keys=["Down", "Up", "Enter"])
    yield case("escape-query", keys=["alpha", "Escape"])
    yield case("last", keys=["Down", "Down", "Enter"])
    yield case("subsequence", keys=["gm", "Enter"])
    yield case("large-empty", [])
    yield case("tree-filter", tree(), ["y", "Enter"])
    yield case("same-name", [symbol("same", 1, 4), symbol("same", 2, 4)], ["Down", "Enter"])
    yield case("method", [symbol("alpha", 5, 3, 6, detail="member")])
    yield case("document-info", [flat("alpha", 5, 3), flat("beta", 6, 3)], ["Down", "Enter"])
    yield case("flat-utf16", [flat("delta", 8, 6)])
    yield case("two-level", tree(), ["Down", "Down", "Enter"])
    yield case("variable", [symbol("x", 1, 4, 13), symbol("y", 2, 4, 13)])
    yield case("crlf", doc=DOC.replace("\n", "\r\n"))
    yield case("no-newline", doc=DOC.rstrip("\n"))
    yield case("title", [symbol("café", 7, 3, detail="ação")])
    yield case("wide-name", [symbol("東京", 6, 3)])
    yield case(
        "two-cell-icon", settings='[plugin_config.lsp_symbols.icons.overrides]\nfunction="fn"'
    )
    yield case(
        "field-icon", tree(), settings='[plugin_config.lsp_symbols.icons.overrides]\nfield="•"'
    )
    yield case("flat-module", [flat("alpha", 5, 3, 2, containerName="source")])
    yield case("alias", [dict(name="beta", kind=12, range=span(6, 0), selectionRange=span(6, 3))])


def errors(exe, vm=None):
    replies = [
        dict(error=dict(code=-32603, message="Index paused")),
        dict(result={}),
        dict(result=[dict(kind=12)]),
        dict(result=[symbol("bad", 0, 0, 30)]),
    ]
    messages = []
    with opened(exe, case("errors"), vm) as (root, run):
        for i, reply in enumerate(replies):
            respond(root, i, **reply)
            messages.append(invoke(run, "LspDocumentSymbols"))
    if not all(m.startswith("Document symbols unavailable: ") for m in messages):
        raise ValueError(messages)
    return messages


def execute(exe, vm, group):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(exe, c, vm), group))


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    group = list(more())
    a, b = [original(m, group) for m in PROFILES]
    compare(a, b)
    expected, repeated = [errors(red(m)) for m in PROFILES]
    compare(expected, repeated)
    messages = {"rust": expected}
    results = {}
    for mode in host.MODES:
        compare(a, execute(host.program(mode), host.worker(mode), group))
        messages[mode] = errors(host.program(mode), host.worker(mode))
        compare(expected, messages[mode])
        results[mode] = [c["name"] for c in group]
        print(mode, len(group), "additional terminal comparisons passed", flush=True)
    verify(info)
    (WORK / "errors.json").write_text(json.dumps(messages, indent=2) + "\n")
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
