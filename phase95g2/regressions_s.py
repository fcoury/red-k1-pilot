"""Additional search cases found during terminal and source review."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_s import case
from reference_s import original, record, encode, PROFILES, WORK, fixed
from verify_s import host, verify, require


def cases():
    yield case("empty-insert-control", "/red", "Enter", "i", "Escape", "n", active=False)
    yield case("append-no-edit", "/red", "Enter", "a", "Escape", "n")
    yield case("insert-after-repeat", "/red", "Enter", "n", "i", "Escape")
    yield case("insert-after-noh", "/red", "Enter", ":noh", "i", "Escape")
    yield case("insert-at-old-match", "/red", "Enter", "l", "h", "i", "Escape")
    yield case("insert-text", "/red", "Enter", "i", "x", "Escape", "n")
    yield case("cancel-prior-disabled", "/red", "Enter", "/cat", "Escape", "n", active=False)
    yield case("cancel-reverse", "?red", "Enter", "/RED", "Escape", "n")
    yield case("literal-dot", r"/a\.b", "Enter", "n", text="a.b axb\na.b end\n")
    yield case("empty-match", "/^", "Enter", "n")
    yield case("multiline", r"/red\ndog", "Enter", "n", text="red\ndog red\ndog\n")
    yield case("tabbed", "/red", "Enter", "n", text="\tred\nx\tred\n")
    yield case("keyword", "*", "n", "N", text="a_b a_b\nabc a_b\n")
    yield case("extended", "/café", "Enter", "n", "h", text="a café cafe\ncafé here\n")
    yield case("no-previous", "n", "N", "/red", "Enter")
    yield case("clear-repeated", "/red", "Enter", ":noh", ":noh", "n")


def compare_rows(expected, rows):
    for a, b in zip(expected, rows, strict=True):
        if encode(a) != encode(b):
            for i, (f, g) in enumerate(zip(a["frames"], b["frames"], strict=True)):
                diff = {k: (f[k], g[k]) for k in f if encode(f[k]) != encode(g[k])}
                if diff:
                    raise ValueError((a["name"], i, diff))
            raise ValueError("name mismatch")


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    group = list(cases())
    expected, repeated = [original(p, group) for p in PROFILES]
    compare_rows(expected, repeated)
    results = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows = list(pool.map(lambda c: record(host.program(mode), c, host.worker(mode)), group))
        compare_rows(expected, rows)
        results[mode] = [r["name"] for r in rows]
        print(mode, len(rows), "additional comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
