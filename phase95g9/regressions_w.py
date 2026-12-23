"""Additional cross-file symbol, query, filtering and batching comparisons."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_w import FILES, case, symbol
from reference_w import (
    WORK,
    PROFILES,
    red,
    opened,
    fixed,
    original,
    record,
    compare,
    respond,
    command,
    request,
    rows,
    showing,
    wait,
    keys,
    send,
    COMMAND,
    stable,
)
from verify_w import host, verify, require


def large(n, filtered=False):
    return [
        symbol(
            f"entry{i:04d}",
            1 if i % 2 else 5,
            file="other.rs" if i % 2 else "sample.rs",
            kind=13 if filtered and i % 2 == 0 else 12,
        )
        for i in range(n)
    ]


def more():
    other = symbol("print_it", 1, file="other.rs", container="util")
    yield case("other-cancel", [other], accept=False)
    yield case("reverse", [other, symbol("alpha", 5)], down=1)
    yield case("empty-to-value", [], "print", [other])
    yield case("kind-excluded", [symbol("value", 0, 0, kind=13)], accept=False)
    yield case("clear-response", [other], "print", [], accept=False)
    yield case("file-detail", [symbol("Widget", 0, 7, "other.rs", 23, "model")])
    yield case(
        "icon-override",
        [other],
        settings='[plugin_config.lsp_symbols.icons.overrides]\n"function"="fn"',
    )
    yield case("unicode-query", [], "雪", [symbol("雪山", 2, file="other.rs")])
    yield case("nested-path", [symbol("parse", 4, file="lib/unit.rs")]) | dict(
        files={"sample.rs": FILES["sample.rs"], "lib/unit.rs": FILES["other.rs"]}
    )
    yield case("filter-rank", [], "ab", [symbol("a_x_b", 5), symbol("a_b", 1, file="other.rs")])
    yield case("camel", [], "fb", [symbol("foobar", 5), symbol("FooBar", 1, file="other.rs")])
    yield case(
        "duplicate-after", [], "run", [symbol("run", 5), symbol("run", 2, file="other.rs")], down=1
    )
    yield case("marked", down=2)
    yield case("intent", [], "print", [symbol("skip", 0, 0, kind=13), other])
    yield case("query-emoji", [], "paint", [symbol("paint", 3, 6, "other.rs")])
    yield case("large-initial", large(65), "entry0063", large(65))
    for n in (64, 65, 127, 128, 129, 257, 513, 1024):
        target = n - 1 if n % 2 == 0 else n - 2
        yield case(f"batch-{n}", [], f"entry{target:04d}", large(n, n % 2 == 1))


def observe(exe, vm, c):
    if c["name"] != "nested-path":
        return record(exe, c, vm)
    with opened(exe, c, vm) as (root, run):
        command(run, COMMAND)
        request(root, run, 0, "")
        respond(root, result=c["initial"])
        view = stable(run, c)
        require("lib/unit.rs:5:4" in view["items"][0] and view["preview"], "missing nested preview")
        keys(run, ["Enter"])
        label = "unit.rs" if vm else "lib/unit.rs"
        screen = wait(run, lambda s: not showing(s) and label in s[-2] and "5:4" in s[-2])
        require(
            "fn parse()" in screen[4] and "struct Widget" in screen[0], "wrong nested destination"
        )
        return dict(name=c["name"], file="lib/unit.rs", position="5:4", frame=view)


def execute(exe, vm, group):
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(lambda c: observe(exe, vm, c), group))


def crossed(exe, vm=None):
    c = case("stale")
    with opened(exe, c, vm) as (root, run):
        command(run, COMMAND)
        request(root, run, 0, "")
        send(run, "pr")
        request(root, run, 1, "pr")
        send(run, "i")
        request(root, run, 2, "pri")
        respond(root, 2, result=[symbol("print_it", 1, file="other.rs")])
        picked = stable(run, c)
        respond(root, 0, result=[symbol("private", 5)])
        respond(root, 1, result=[symbol("prior", 6)])
        wait(run, lambda s: (root / "sent-1").exists())
        current = stable(run, c)
        require(
            picked == current and "print_it" in current["items"][0],
            "old result replaced current query",
        )
        keys(run, ["Enter"])
        wait(
            run,
            lambda s: not showing(s) and "other.rs" in s[-2] and s[-2].rstrip().endswith(" 2:4"),
        )
        return current


if __name__ == "__main__":
    fixed()
    receipt = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(receipt)
    group = list(more())
    a, b = [execute(red(m), None, group) for m in PROFILES]
    compare(a, b)
    results = {}
    stale = {"rust-" + m: crossed(red(m)) for m in PROFILES}
    for mode in host.MODES:
        exe, vm = host.program(mode), host.worker(mode)
        compare(a, execute(exe, vm, group))
        stale[mode] = crossed(exe, vm)
        results[mode] = [c["name"] for c in group]
        print(
            mode,
            len(a),
            "additional workspace matches and out-of-order responses passed",
            flush=True,
        )
    require(all(v == stale["rust-debug"] for v in stale.values()), "stale response difference")
    verify(receipt)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
    (WORK / "stale.json").write_text(json.dumps(stale, indent=2) + "\n")
