"""Larger lists, duplicate labels, batch boundaries and the original truncation rule."""

from concurrent.futures import ThreadPoolExecutor
import json
import re
import shlex
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_z import (
    WORK,
    PROFILES,
    red,
    fixed,
    record,
    outline,
    compare,
    opened,
    show,
    wait,
    showing,
    send,
    keys,
    settled,
    rows,
    status,
    frame,
)
from verify_z import host, verify, require


def more():
    for i in (63, 66, 127, 192, 193, 255, 256, 258, 511, 513):
        yield outline(f"count-{i}", i, i - 1, early=i % 2 == 1)
    yield outline("nested-cross", 201, 192, True, style="tree")
    yield outline("utf16-at-boundary", 193, 64, True, style="unicode")
    yield outline("flat-tail", 333, 332, True, style="flat")
    yield outline(
        "quoted-override",
        217,
        176,
        True,
        settings='[plugin_config.lsp_symbols.icons.overrides]\n"function" = "Go"',
    )
    yield outline("escape-filter", 217, 210, True, accept=False)
    yield outline("filtered-cancel", 500, 455, False, accept=False)
    yield outline("no-query", 1000, accept=False)


def limits():
    yield outline("maximum", 4096, 4095, True)
    yield outline("truncated", 4097, 4095, True)


def edge(exe, c, vm):
    with opened(exe, c, vm) as (root, run):
        # Read the first paint from the terminal byte stream. A screen poll
        # can already be one or more batches ahead when it returns.
        log = root / "output"
        run("pipe-pane", "-t", "pilot", "exec cat > " + shlex.quote(str(log)))
        show(root, run, c)
        send(run, c["query"])
        expected = "4096 symbols" + (
            " (results truncated: first 4096 of 4097)" if c["total"] > 4096 else ""
        )
        wait(
            run,
            lambda s: status(s) == expected and any("╴" in r and c["query"] in r for r in s),
            seconds=120,
        )
        wait(run, lambda s: frame(s, c)["preview"])
        view = frame(rows(run), c)
        first = re.search(rb"Loading 0/(\d+) symbols", log.read_bytes())
        require(first and int(first[1]) == c["total"], "incorrect loading count")
        keys(run, ["Enter"])
        wait(run, lambda s: not showing(s) and s[-2].rstrip().endswith(" 4096:4"))
        return dict(
            name=c["name"], initial=int(first[1]), status=expected, frame=view, position="4096:4"
        )


def navigation(exe, vm, mode):
    c = outline(mode, 64 if mode == "wide-64" else 65)
    if mode.startswith("wide"):
        for i, symbol in enumerate(c["symbols"]):
            symbol["name"] = f"start{i:04d}" + "x" * 2341
    with opened(exe, c, vm) as (root, run):
        show(root, run, c)
        settled(run, "")
        if mode == "page":
            run("send-keys", "-t", "pilot", "PageDown", "PageDown", "PageUp")
        elif mode == "scroll":
            keys(run, ["Down"] * 8 + ["Up"])
        else:
            keys(run, ["Down"])
        at = 1 if mode.startswith("wide") else 7
        label = f"start{at:04d}" if mode.startswith("wide") else f"item{at:04d}"
        screen = wait(run, lambda s: any("›" in r and "╴" in r and label in r for r in s))
        visible = [
            m[0] for line in screen if "╴" in line and (m := re.search(r"(item|start)\d{4}", line))
        ]
        keys(run, ["Enter"])
        wait(run, lambda s: not showing(s) and s[-2].rstrip().endswith(f" {at+1}:4"))
        return dict(name=mode, visible=visible, target=at)


def run(exe, vm=None):
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(lambda c: record(exe, c, vm), more()))
    # Big results run one at a time, including on the original debug CLI.
    rows.extend(navigation(exe, vm, m) for m in ("page", "scroll", "wide-64", "wide-65"))
    edges = [edge(exe, c, vm) for c in limits()]
    return rows + edges


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    a, b = [run(red(m)) for m in PROFILES]
    compare(a, b)
    data = {"rust": a[-2:]}
    results = {}
    for mode in host.MODES:
        actual = run(host.program(mode), host.worker(mode))
        compare(a, actual)
        data[mode] = actual[-2:]
        results[mode] = [c["name"] for c in actual]
        print(mode, len(a), "additional incremental terminal matches", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
    (WORK / "limits.json").write_text(json.dumps(data, indent=2) + "\n")
