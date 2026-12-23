"""Larger lists, duplicate labels, batch boundaries and the original truncation rule."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_z import WORK, PROFILES, red, fixed, record, outline, compare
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


def run(exe, vm=None):
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(lambda c: record(exe, c, vm), more()))
    # Big results run one at a time, including on the original debug CLI.
    edges = [record(exe, c, vm) for c in limits()]
    for i, row in enumerate(edges):
        expected = "4096 symbols" + (" (results truncated: first 4096 of 4097)" if i else "")
        require(row["position"] == "4096:4" and row["status"] == expected, "wrong truncation")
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
