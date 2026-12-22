"""Challenge pane restoration in native Red and K1 terminals."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_r import entry, case
from reference_r import WORK, fixed, original, PROFILES, record, encode
from verify_r import host, verify, require


def extra():
    yield case("with-space", [entry(0, "a file.txt", 1, 0)], 0, files={"a file.txt": "text here\n"})
    yield case("unchanged", [entry(0, "a.txt", 0, 0)], 0)
    yield case("sparse-dirty", [entry(4, "a.txt", dirty=True), entry(12, "b.txt", 3, 0)], 12)
    yield case(
        "missing-dirty",
        [entry(0, "gone.txt"), entry(1, "b.txt", dirty=True), entry(2, "a.txt", 1, 0)],
        2,
    )
    yield case("fallback", [entry(0, "missing.txt"), entry(1, "b.txt", 1, 1)], 0)
    yield case(
        "collapsed", [entry(0, "a.txt", 0, 0), entry(1, "a.txt", 1, 1), entry(2, "b.txt")], 1
    )
    yield case("empty-document", [entry(0, "empty.txt", 0, 0)], 0, files={"empty.txt": ""})
    yield case("crlf", [entry(0, "crlf.txt", 2, 1)], 0, files={"crlf.txt": "one\r\ntwo\r\n"})
    yield case("last-line", [entry(0, "a.txt", 2, 6)], 0)
    yield case("old-column", [entry(0, "a.txt", 999, 0)], 0)
    yield case("startup-unrelated", paths=["c.txt"], absolute=True)
    yield case("v1-absolute", version=1, absolute=True)
    yield case("emoji", [entry(0, "face.txt", 2, 0)], 0, files={"face.txt": "👨‍👩‍👧 abc\n"})
    yield case(
        "multiple",
        [entry(i, f"file{i}.txt", 2, 0) for i in range(10)],
        8,
        files={f"file{i}.txt": f"file {i} ok\n" for i in range(10)},
    )
    yield case(
        "config-default", [entry(10, "paper.md", 1, 1)], 10, files={"paper.md": "one\ntwo\n"}
    )
    yield case(
        "sparse-reordered",
        [entry(32, "c.txt"), entry(4, "a.txt", 1, 0), entry(13, "b.txt", 1, 1)],
        4,
    )


def panes():
    def one(name, body, x=1, y=0, top=0, **options):
        c = case(name, [entry(0, "a.txt", x, y)], 0, files={"a.txt": body})
        c["saved"]["window_layout"]["root"].update(cy=y - top, vtop=top, **options)
        c["saved"]["buffers"][0]["viewport_top"] = top
        return c

    long = "abcdefg " * 19 + "\nend\n"
    lines = "".join(f"row #{i} left\n" for i in range(100))
    yield one("wrap-default", long, 88)
    yield one("wrap-enabled", long, 88, wrap=True)
    yield one("wrap-disabled", long, 88, wrap=False)
    yield one("pan", "abcdefghijklmnop\nend\n", 9, wrap=False, vleft=5)
    yield one("last-page", lines, 1, 94, 90, wrap=True)
    yield one("last-page-no-wrap", lines, 1, 94, 90, wrap=False)
    for axis in ("cx", "cy"):
        c = one("wide-" + axis, "abc\ndef\n", 0, 0, wrap=False)
        c["saved"]["window_layout"]["root"][axis] = 2**31
        yield c
    for wrap in (False, True):
        c = one(f"inactive-shrunk-{wrap}", "short\n", 1, wrap=wrap)
        c["files"]["b.txt"] = "a\nother long sentence\n"
        c["saved"]["buffers"].append(dict(entry(1, "b.txt", 5, 0), viewport_top=1))
        yield c
        c = one(f"remember-wrap-{wrap}", "short\n", 1, wrap=wrap)
        c["files"]["b.txt"] = lines
        c["saved"]["buffers"].append(dict(entry(1, "b.txt", 5, 94), viewport_top=90))
        yield c
    for dirty in (True, False):
        c = case(
            f"skip-window-{dirty}",
            [
                entry(0, "a.txt"),
                entry(1, "c.txt" if dirty else "gone.txt", dirty=dirty),
                entry(2, "b.txt"),
            ],
            1,
        )
        c["saved"]["current_buffer_index"] = 2
        yield c


def compare_rows(expected, rows):
    for a, b in zip(expected, rows, strict=True):
        if encode(a) != encode(b):
            for i, (old, new) in enumerate(zip(a["views"], b["views"], strict=True)):
                if old != new:
                    raise ValueError((a["name"], i, old, new))
            raise ValueError("case identity")


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    group = [*extra(), *panes()]
    expected, repeated = [original(p, group) for p in PROFILES]
    compare_rows(expected, repeated)
    results = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows = list(pool.map(lambda c: record(host.program(mode), c, host.worker(mode)), group))
        compare_rows(expected, rows)
        results[mode] = [r["name"] for r in rows]
        print(mode, len(rows), "additional session comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
