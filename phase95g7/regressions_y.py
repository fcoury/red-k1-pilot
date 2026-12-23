"""Compare extra Rust and K1 journeys through the original outline callback."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import random
import sys
import tempfile
import time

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
    install,
    launch,
    ready,
    wait,
    showing,
    command,
    keys,
    rows,
    send,
)
from cases_y import DOC, case, symbol, flat, tree, functions, span
from verify_y import host, verify, require


def more():
    # Score ties matter because Enter follows the highest-ranked row.
    # Vary word boundaries and case while keeping every row a match.
    for i in range(24):
        rng = random.Random(i)
        query = ("a", "ab", "aa", "ac", "abc", "ab", "ab", "bc", "ax", "bb")[i % 10]
        names = [
            "".join(
                rng.choice(("a", "_", " ", "x", "X", "aX", "123", "")) + rng.choice((c, c.upper()))
                for c in query
            )
            + str(j)
            for j in range(5)
        ]
        yield case(
            f"rank-{i}",
            [symbol(n, j, 3) for j, n in enumerate(names)],
            [query, "Enter"],
            doc="".join(f"fn item{j}() {{}}\n" for j in range(5)),
        )
    yield case("short-gap", [symbol("a_x_b", 5, 3), symbol("a_b", 6, 3)], ["ab", "Enter"])
    yield case("word-break", [symbol("foobar", 5, 3), symbol("FooBar", 6, 3)], ["fb", "Enter"])
    yield case(
        "near-match",
        [symbol("xxxxa", 5, 3), symbol("a_x_a", 6, 3), symbol("xa", 7, 3)],
        ["a", "Enter"],
    )
    yield case("multiline", [symbol("alpha", 5, 3, detail="fn(\n    x: i32,\n)")])
    yield case("long-detail", [symbol("alpha", 5, 3, detail="x" * 100)])
    yield case("visible-window", [symbol("item" + str(i), 5, 3) for i in range(8)])
    for label, option in [
        ("comment", 'function="F" # "comment"'),
        ("case-key", 'Function="Z"'),
        ("quoted-key", '"function"="F"'),
        ("icon-width", 'function="Func"'),
        ("long-icon", 'function="' + "x" * 65 + '"'),
    ]:
        yield case(label, settings="[plugin_config.lsp_symbols.icons.overrides]\n" + option)
    yield case("down-up", keys=["Down", "Up", "Enter"])
    yield case("escape-query", keys=["alpha", "Escape"])
    yield case("last", keys=["Down", "Down", "Enter"])
    yield case("subsequence", keys=["gm", "Enter"])
    yield case("empty-after-load", [])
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
    yield case(
        "selection-inside-range",
        [dict(name="beta", kind=12, range=span(6, 0, 7), selectionRange=span(6, 3))],
    )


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


def edge(exe, vm, disconnect):
    # The final empty line has no preview text. A server failure can
    # also put a persistent notification alongside the quit command.
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        doc = DOC if disconnect else "foo\n"
        cfg, server, args = install(root, case("lifetime", doc=doc), vm)
        if disconnect:
            body = server.read_text()
            require(body.count("while True:") == 1, "server loop")
            server.write_text(body.replace("while True:", 'while not (root / "stop").exists():'))
            result = [symbol("beta", 6, 3)]
            expected = "7:4"
        else:
            result = [dict(name="last", kind=12, range=span(1, 0, 0))]
            expected = "1:1"
        with launch(
            exe, root, [*args, "sample.rs"], settings=cfg, server=None if vm else server
        ) as run:
            ready(root, run, vm)
            respond(root, result=result)
            command(run, "LspDocumentSymbols")
            s = wait(run, showing)
            shown = "7:4" if disconnect else "2:1"
            require(any("╴" in line and shown in line for line in s), "missing row")
            if disconnect:
                (root / "stop").touch()
                wait(run, lambda lines: "server" in lines[-1].lower() and showing(lines))
            keys(run, ["Enter"])
            wait(
                run,
                lambda lines: not showing(lines) and lines[-2].rstrip().endswith(" " + expected),
            )
            time.sleep(0.1)
            require("failed" not in rows(run)[-1].lower(), "selection failed")
            send(run, ":qa!")
            wait(run, lambda lines: lines[-1].strip().startswith(":qa!"))
            keys(run, ["Enter"])
            deadline = time.monotonic() + 6
            while (
                run(
                    "display-message", "-p", "-t", "pilot", "#{pane_dead} #{pane_dead_status}"
                ).strip()
                != "1 0"
            ):
                require(time.monotonic() < deadline, "unclean exit")
                time.sleep(0.025)
        require((root / "sample.rs").read_bytes() == doc.encode(), "unexpected write")
        return dict(display=shown, cursor=expected)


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
    programs = {
        **{"rust-" + m: (red(m), None) for m in PROFILES},
        **{m: (host.program(m), host.worker(m)) for m in host.MODES},
    }
    edges = {
        m: dict(trailing=edge(*pair, False), disconnect=edge(*pair, True))
        for m, pair in programs.items()
    }
    results = {}
    for mode in host.MODES:
        compare(a, execute(host.program(mode), host.worker(mode), group))
        messages[mode] = errors(host.program(mode), host.worker(mode))
        compare(expected, messages[mode])
        results[mode] = [c["name"] for c in group]
        print(mode, len(group), "additional terminal comparisons passed", flush=True)
    verify(info)
    (WORK / "edges.json").write_text(json.dumps(edges, indent=2) + "\n")
    (WORK / "errors.json").write_text(json.dumps(messages, indent=2) + "\n")
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
