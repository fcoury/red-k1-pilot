"""Replay the two readers' scroll, paging and small-screen findings."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_split import WORK, host, verify, fixed, require
from reference_split import (
    opened,
    prepare,
    frame,
    focus,
    red,
    PROFILES,
    CHORD,
    command,
    history,
    send,
    choose,
    compare,
)
from cases_split import split, SOURCE, WORD
from live_split import resize


def examples():
    for axis in ("horizontal", "vertical"):
        for variant in ("command", "new", "reuse"):
            across = axis == "vertical"
            c = split(
                axis + "-" + variant,
                axis,
                preload=variant == "reuse",
                motion="64l" if across else "16j",
            )
            c["files"][SOURCE] = (
                "".join(f"{n:02}abc" for n in range(14)) + "123\n"
                if across
                else "".join(f"line{i}\n" for i in range(1, 25))
            )
            yield dict(c, ordinary=variant == "command")
    c = split("far-source", motion="53j3l")
    c["files"][SOURCE] = "".join(f"line{i}\n" for i in range(1, 131))
    yield c
    for key in ("PageDown", "C-d"):
        for w, h, axis, line in [(80, 24, "vertical", 7), (100, 20, "horizontal", 11)]:
            c = split(f"{key}-{w}", axis, body="".join(f"orchid39 row{i}\n" for i in range(1, 16)))
            yield dict(c, size=(w, h), key=key, position=f"{line}:1")
    for h in range(10, 17):
        body = "".join((WORD if i == 15 else f"line{i}") + "\n" for i in range(1, 30))
        yield dict(split(f"short-{h}", body=body), size=(48 if h == 10 else 80, h), position="15:1")
    yield split("repeat", motion="2j4l", dirty=True)


def check(exe, vm, c):
    try:
        return run_case(exe, vm, c)
    except Exception as exc:
        raise RuntimeError(f"{c['name']}: {exc}") from exc


def run_case(exe, vm, c):
    with opened(exe, c, vm) as (root, run):
        if c.get("ordinary"):
            send(run, c["motion"])
            time.sleep(0.11)
            command(run, ("vsplit " if c["axis"] == "vertical" else "split ") + c["path"])
        else:
            prepare(run, c)
            if "size" in c and c["size"] != (80, 24):
                resize(run, *c["size"])
                time.sleep(0.16)
            if "key" in c:
                run("send-keys", "-t", "pilot", c["key"])
                time.sleep(0.16)
            run("send-keys", "-t", "pilot", CHORD[c["axis"]])
        frames = [frame(run, c, 2)]
        if "position" in c:
            require(frames[0]["position"] == c["position"], str(frames[0]))
        for side in (1, 2):
            focus(run)
            frames.append(frame(run, c, side))
        if c["name"] == "repeat":
            for query, axis in [("opens", "vertical"), (WORD, "horizontal")]:
                command(run, "close")
                frames.append(frame(run, c, 0))
                if query == "opens":
                    send(run, "u")
                    frames.append(frame(run, c, 0))
                    require(not frames[-1]["dirty"], "undo after close")
                choose(run, dict(c, queries=[query]))
                run("send-keys", "-t", "pilot", CHORD[axis])
                frames.append(frame(run, c, 2))
        saved = history(root, vm)
        if c["name"] == "repeat":
            require(saved == [WORD, "opens"], "query ordering")
        return dict(name=c["name"], frames=frames, history=saved)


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
            actual = list(pool.map(lambda c: check(exe, vm, c), examples()))
        if first is None:
            first = actual
        compare(first, actual)
        results[m] = [r["name"] for r in actual]
        print(m, len(actual), "review checks passed", flush=True)
    verify(info)
    (WORK / "review.json").write_text(json.dumps(results, indent=2) + "\n")
