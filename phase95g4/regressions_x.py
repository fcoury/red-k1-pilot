"""Exercise additional clean/dirty selections, scrolling and persisted view identity."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_x import case, FILES
from reference_x import (
    WORK,
    PROFILES,
    original,
    record,
    prepare,
    arguments,
    red,
    saved_session,
    launch,
    start,
    end,
    wait,
    send,
    rows,
    compare,
    fixed,
)
from verify_x import host, verify, require


def more():
    yield case("later-active", ":bn", "jl", "ix<Esc>", quit="qa!")
    yield case("discard-second", "ll", ":bn", "ix<Esc>", ":bn", quit="qa!")
    yield case(
        "dirty-third", ":bn", ":bn", "iX<Esc>", paths=("a.txt", "b.txt", "c.txt"), quit="qa!"
    )
    yield case(
        "first-hidden",
        "iY<Esc>",
        ":bn",
        "iX<Esc>",
        ":bn",
        "j",
        paths=("a.txt", "b.txt", "c.txt"),
        quit="qa!",
    )
    yield case("saved", "iX<Esc>", ":w", "jl")
    yield case("open", ":e b.txt", ":e c.txt", "jl", paths=["a.txt"])
    yield case("repeat-path", "j", paths=["a.txt", "a.txt"])
    yield case("uppercase", paths=["A.TXT"], files={"A.TXT": "upper\ncase\n"})
    yield case("unicode-name", "jll", paths=["雪.md"], files={"雪.md": "hello\nwide 字\n"})
    yield case("empty-file", paths=["empty.txt"], files={"empty.txt": ""})
    yield case("empty-tail", "j", paths=["empty.txt"], files={"empty.txt": "test\n\n"})
    yield case("no-lf", "ll", paths=["none.md"], files={"none.md": "short line"})
    yield case("mixed-cr", "j", paths=["x.txt"], files={"x.txt": "one\rtwo\rthree\r"})
    yield case("long", "99j", "ll", paths=["x.txt"], files={"x.txt": "row here\n" * 100})
    yield case(
        "long-wrap", "99j", "ll", paths=["x.txt"], files={"x.txt": "row here\n" * 100}, wrap=True
    )
    yield case(
        "wrapped-nl",
        "$",
        "j",
        paths=["x.txt"],
        files={"x.txt": "line" * 50 + "\nnext\n"},
        wrap=True,
    )
    yield case("h-scroll", "$", paths=["x.txt"], files={"x.txt": "line" * 50 + "\nnext\n"})
    yield case("tabs", "ll", paths=["x.txt"], files={"x.txt": "a\tb\tc\n"})
    yield case("unicode-wide", "ll", paths=["x.txt"], files={"x.txt": "😀é字 hello\n"})

    yield case("large-id", ":bn", "jll", ":bn", "iWORK<Esc>", paths=list(FILES), quit="qa!")
    yield case("second-write", ":bn", "jll", "ihello<Esc>", quit="wq")
    yield case(
        "absolute-jump", "59jll", paths=["x.txt"], files={"x.txt": "short row\n" * 180}, wrap=True
    )
    yield case(
        "wrapped-steps", "j" * 50 + "130l", paths=["x.txt"], files={"x.txt": WIDE * 50}, wrap=True
    )
    yield case(
        "dirty-selection", "130liX<Esc>", files={"a.txt": WIDE, "b.txt": "more text\n"}, quit="qa!"
    )
    yield case(
        "wrap-hidden",
        "14j130l",
        ":bn",
        "jl",
        files={"a.txt": WIDE * 10, "b.txt": "b\nmore text\n"},
        wrap=True,
    )


WIDE = "".join(f"{n:02d}abcdef" for n in range(45)) + "\nnext\n"


def counted_view(exe, worker=None):
    # Compare each editor with its own pre-quit viewport. The inherited
    # counted-motion difference is recorded separately in the report.
    c = case("counted-viewport", paths=["x.txt"], files={"x.txt": WIDE * 50}, wrap=True)
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d).resolve()
        settings = prepare(root, c, worker, False)
        screens = []
        for saving in (True, False):
            flags = arguments(worker, saving) if worker else []
            with launch(
                exe, root, [*flags, *(c["paths"] if saving else [])], settings=settings
            ) as run:
                start(run)
                if saving:
                    if worker:
                        wait(run, lambda s: "Loaded session_restore" in s[-1])
                    else:
                        time.sleep(0.15)
                    send(run, "50j130l")
                s = wait(run, lambda r: "51:131" in r[-2])
                screens.append(s[:-2])
                end(run, "qa")
            if saving:
                window = saved_session(root, worker)["window_layout"]["root"]
        require(screens[0] == screens[1], "wrapped viewport changed on restart")
        require(window["cy"] + window["vtop"] == 50 and window["cx"] == 130, "wrong saved cursor")
        return {k: window[k] for k in ("vtop", "cy", "skipcol", "cx")}


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    group = list(more())
    expected, repeated = [original(p, group) for p in PROFILES]
    compare(expected, repeated)
    results = {}
    viewports = {m: counted_view(red(m)) for m in PROFILES}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            actual = list(
                pool.map(lambda c: record(host.program(mode), c, host.worker(mode)), group)
            )
        compare(expected, actual)
        results[mode] = [r["name"] for r in actual]
        viewports["k1-" + mode] = counted_view(host.program(mode), host.worker(mode))
        print(mode, len(actual), "extra round trips and viewport retention passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
    (WORK / "viewports.json").write_text(json.dumps(viewports, indent=2) + "\n")
