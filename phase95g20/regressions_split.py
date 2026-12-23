"""Compare additional real results, selection order, byte positions and reuse."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_split import WORK, host, verify, fixed
from cases_split import SOURCE, WORD, split
from reference_split import record, red, PROFILES, compare


def more():
    for i, c in enumerate(variants()):
        yield dict(c, axis="vertical" if i % 2 else "horizontal")


def variants():
    for i, prefix in enumerate(
        ["", "   ", "λ ", "漢字", "e\u0301", "a🌙b", "🌙🌙 ", "+ ", "👩‍💻 "]
    ):
        yield split(f"prefix-{i}", body="header\n" + prefix + WORD + " test\n", preload=i % 2 == 1)
    for n in range(5):
        yield split(f"row-{n}", body="".join(f"{i} " + WORD + "\n" for i in range(5)), down=n)
    for i, query in enumerate(
        ["orchid[0-9]+", "^ +orchid", "(?i)orchid39", r"\borchid39\b", "[oO]rchid39"]
    ):
        yield split(f"regex-{i}", query=query)
    yield split("same-on-second-row", path=SOURCE, body="header\n" + WORD + "\n" + WORD, down=1)
    yield split("reuse-changed-query", preload=True, replace="amber")
    yield split("dirty-changed-query", dirty=True, replace="blue")
    yield split("scrolled-match", body="abc\n" * 25 + WORD + "\n" + "end\n" * 16)
    for i, path in enumerate(
        ["dir/a_b.txt", "dir/upper.TXT.txt", "dir/deeper/flower-91.txt", "a.txt"]
    ):
        yield split(f"file-{i}", path=path, preload=i % 2 == 0)
    yield split("cancel-current", path=SOURCE, cancel=True)
    yield split("cancel-dirty", dirty=True, cancel=True)
    yield split("cancel-changed", replace="amber", cancel=True)
    yield split("last-line", body="first\nx\ny\nz\nx orchid39")
    yield split("crlf-file", body="first\r\nx\r\ny\r\nz\r\n🌙 orchid39\r\n", preload=True)


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    first = None
    results = {}
    for m in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (red(m[5:]), None) if m.startswith("rust-") else (host.program(m), host.worker(m))
        with ThreadPoolExecutor(max_workers=3) as pool:
            actual = list(pool.map(lambda c: record(exe, c, vm), more()))
        if first is None:
            first = actual
        compare(first, actual)
        results[m] = [r["name"] for r in actual]
        print(m, len(actual), "extra selection comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
