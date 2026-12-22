"""Additional search cases found during terminal and source review."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_s import case, TEXT, PLUGIN
from reference_s import (
    original,
    record,
    encode,
    PROFILES,
    WORK,
    fixed,
    red,
    stable,
    launch,
    start,
    expect,
    end,
    send,
    keys,
)
from verify_s import host, verify, require


def cases():
    yield case("count-word", "2*")
    yield case("count-mixed", "2*", "n", text="a ab a abc ab\n")
    yield case("count-query", "2/a", "Enter", "2?a", "Enter", text="a a a\n")
    yield case("count-repeat", "/red", "Enter", "2n", "2N", "12n")
    yield case("count-forward", "2/red", "Enter", "n")
    yield case("count-reverse", "2?red", "Enter", "n")
    yield case("edit-middle", "/a", "Left", "b", "Enter", text="a ba\n")
    yield case("erase-middle", "/rzed", "Left", "Left", "Backspace", "Enter")
    yield case("dirty-reload", "/red", "Enter", "i", "x", "Escape", ":e!", "n")
    yield case("reload-control", "*", "x", ":e!", "n", text="a a a\n", active=False)
    yield case("move-draft", "/rd", "Left", "e", "Right", "Enter")
    yield case("insert-erase", "/red", "Enter", "i", "x", "Backspace", "Escape")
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


BURSTS = {
    "insert-burst": ["i", "Escape"],
    "append-burst": ["a", "Escape"],
    "erase-burst": ["i", "x", "BSpace", "Escape"],
    "cancel-burst": ["j", "/", "Escape"],
    "new-burst": ["j", "/", "c", "a", "t", "Enter"],
}


def burst(exe, vm, name):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "a.txt").write_text(TEXT)
        (root / "red/plugins").mkdir(parents=True)
        (root / "red/plugins/trial.lua").write_bytes(PLUGIN.read_bytes())
        args = ["--plugin-host", str(vm)] if vm else []
        settings = "wrap = false" + ("" if vm else '\n[plugins]\ntrial="trial.lua"')
        with launch(exe, root, [*args, "a.txt"], settings=settings) as run:
            start(run)
            if vm:
                expect(run, "plugin-load red/plugins/trial.lua", "Loaded trial")
            send(run, "/red")
            stable(run)
            keys(run, ["Enter"])
            stable(run)
            run("send-keys", "-t", "pilot", *BURSTS[name])
            first = stable(run)
            send(run, "l")
            second = stable(run)
            # Confirm a trailing blank left by screen erasure is absent
            # from the actual file, including the insert/backspace case.
            end(run, "wq")
        require((root / "a.txt").read_text() == TEXT, "burst wrote a file")
        return dict(name=name, frames=[first, second])


def bursts(exe, vm=None):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda name: burst(exe, vm, name), BURSTS))


def rendered(row):
    if row["name"] not in ("erase-burst", "dirty-reload", "reload-control", "insert-erase"):
        return row
    # tmux retains a single uncolored erase cell when Red shortens a
    # row. These four fixtures contain no trailing spaces.
    frames = []
    for frame in row["frames"]:
        body = [
            (s[:-1], ink[:-1]) if s.endswith(" ") and ink.endswith(".") else (s, ink)
            for s, ink in frame["body"]
        ]
        frames.append(dict(frame, body=body))
    return dict(row, frames=frames)


def compare_rows(expected, rows):
    for a, b in zip(expected, rows, strict=True):
        a, b = rendered(a), rendered(b)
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
    expected, repeated = [original(p, group) + bursts(red(p)) for p in PROFILES]
    compare_rows(expected, repeated)
    results = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            rows = list(pool.map(lambda c: record(host.program(mode), c, host.worker(mode)), group))
        rows += bursts(host.program(mode), host.worker(mode))
        compare_rows(expected, rows)
        results[mode] = [r["name"] for r in rows]
        print(mode, len(rows), "additional comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
