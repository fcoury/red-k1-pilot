"""Reader findings and neighboring controls, independent of the frozen cohort."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baseline import WORK, PROFILES, compare, observe, fixed
from fixtures import case, change, apply, script, undo
from verify import record, host, verify


def examples():
    start = (1, 0)
    insert = change(start, start, "\n")
    boundary = change((0, 0), start, "!", "\r")
    remove = change(start, (1, 1), "", "X")
    for name, text, edits in [
        ("end-join", "\r", [boundary, insert]),
        ("end-now-identical", "\r", [change((0, 0), start, "\r\n", "\r"), insert]),
        ("end-join-delete", "\rX\n", [boundary, remove]),
        ("initial-noop", "\r", [change((0, 0), start, "\r", "\r"), insert]),
        (
            "final-noop",
            "a\rXb",
            [change((0, 1), start, "\r\n", "\r"), change(start, (1, 1), "\n", "X")],
        ),
        ("start-join", "a\rb", [change(start, start, "X"), insert]),
        ("start-join-delete", "a\rX\nb", [change(start, start, "Y"), remove]),
        ("same-start-control", "a\rb", [insert, change(start, start, "X")]),
        ("repeated-start", "α\rβ", [change(start, start, "X"), change(start, start, "Y"), insert]),
        ("zero-net", "a", [change(0, 0, "a"), change(0, 1, "")]),
    ]:
        yield case(name, text, apply(edits))
        yield case(name + "-undo", text, apply(edits, after=undo()))
    for name, path in [
        ("alias", "t/../doc.md"),
        ("relative", "./doc.md"),
        ("missing", "missing.md"),
    ]:
        yield case(
            name + "-snapshot",
            "x",
            script(
                'local r,e=ctx.documents.snapshot("'
                + path
                + '"); if r then return report(r.document.text) end; return report(e.message)'
            ),
        )
        edits = [change(0, 1, "Y")]
        yield case(name + "-apply", "x", apply(edits).replace("path=d.path", f'path="{path}"'))
        answer = undo().replace("path=d.path", f'path="{path}"')
        yield case(name + "-undo", "x", apply(edits, after=answer))


def main():
    fixed()
    receipt = WORK / ("verified.json" if "--scored" in sys.argv else "public.json")
    info = json.loads(receipt.read_bytes())
    verify(info)
    cases = list(examples())
    refs = [[observe(p, c) for c in cases] for p in PROFILES]
    compare(*refs)
    reports = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            actual = list(
                pool.map(lambda c: record(host.program(mode), host.worker(mode), c), cases)
            )
        compare(refs[0], actual)
        reports[mode] = [c["name"] for c in cases]
        print(mode, len(actual), "review journeys passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
