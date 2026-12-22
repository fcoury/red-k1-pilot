"""Additional terminal journeys on Rust and the frozen K1 candidate."""

from concurrent.futures import ThreadPoolExecutor
import json
import sys
from cases_v import DOC, WIDE, case
from reference_v import WORK, PROFILES, fixed, original, record, compare
from verify_v import verify, host, require


def more():
    yield case("reload", ":e!")
    yield case("mid", "16G", text="    x\n" * 30)
    wrapped = "    " + "x" * 160 + "\n"
    yield case("wrapped-end", "G", text=wrapped * 20, wrap=True)
    yield case("wrapped-tail", "G", text=wrapped * 30 + "    y\n", wrap=True)
    yield case("wrapped-motion", "18j", "2k", "3j", text=wrapped * 30, wrap=True)
    yield case("end", "ll", "G", "gg", text="hello\nworld\nfinal\n")
    yield case("absolute", "G", "2G", "99G", "1G")
    yield case("long", "59G", "G", "25G", text=DOC * 12)
    yield case("wrapped-jump", "50j", "130l", "2k", text=WIDE * 50, wrap=True)
    yield case("wrapped-absolute", "51G", "130l", "G", text=WIDE * 50, wrap=True)
    yield case("tall", "j", "k", "j", text="first\n    " + "abc" * 650 + "\nlast\n", wrap=True)
    yield case("edges", "j", "$", "0", text="x\n    " + "x" * 180 + "\n        child\n")
    yield case("tabs-blanks", "j", "j", "j", text="a\n\tb\n\n\t\tc\n\td\n")
    yield case("empty", "i    test<Esc>", "u", text="")
    yield case("undo", "2j", "i    <Esc>", "u", "j")
    yield case("no-lf", "G", "2G", text="top\n    mid\n        tail")
    yield case("switch-back", "j", ":bn", "j", ":bp", ":bn")
    yield case("deep", "j", "j", "j", text="a\n" + " " * 48 + "b\n" + " " * 40 + "c\n    d\n")
    yield case("windows", "j", "j", "G", text=DOC.replace("\n", "\r\n"))


def run(exe, vm, cases):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(exe, c, vm), cases))


def wrapped_center():
    # Red computes decorations before the wrap pass moves the top from
    # logical line 5 to 9. Keep the raw difference, outside parity totals.
    c = case("wrapped-center", "16G", "l", "j", text=("    " + "x" * 160 + "\n") * 30, wrap=True)
    a, b = [original(m, [c]) for m in PROFILES]
    compare(a, b)
    source = a[0]["screens"]
    result = {"rust": source}
    for mode in host.MODES:
        actual = record(host.program(mode), c, host.worker(mode))["screens"]
        require(actual[::3] == source[::3], "initial or subsequent vertical movement")
        for index in (1, 2):
            before = source[index]
            require(
                before["guides"] == [[i, 5, "28;28;34", False] for i in range(12)],
                "Rust wrapped scope changed",
            )
            lines = [row[:5] + "│" + row[6:] for row in before["lines"]]
            guides = [
                [i, 5, "16;16;20" if i == 21 and index == 1 else "42;42;50", i != 21 or index != 1]
                for i in range(22)
            ]
            require(
                actual[index] == dict(before, lines=lines, guides=guides),
                "unexpected wrapped scope",
            )
        result[mode] = actual
    (WORK / "wrapped-center.json").write_text(json.dumps(result, indent=2) + "\n")
    print("wrapped-center: recorded the known 12 vs 22 guide difference")


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    cases = list(more())
    a, b = [original(m, cases) for m in PROFILES]
    compare(a, b)
    result = {}
    for mode in host.MODES:
        compare(a, run(host.program(mode), host.worker(mode), cases))
        result[mode] = [c["name"] for c in cases]
        print(mode, len(cases), "additional Rust comparisons passed", flush=True)
    wrapped_center()
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(result, indent=2) + "\n")
