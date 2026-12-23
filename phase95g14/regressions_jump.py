"""Additional rendering, selection and mode comparisons with the original executable."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_jump import WORK, host, fixed, verify, require, compare
from reference_jump import opened, ready, mouse, wait, stable, keys, send, PROFILES, red, record
from cases_jump import aim, sym, region, cells


def cases():
    for i in range(-3, 5):
        yield aim(f"boundary-{i}", offset=i)
    for b in (1, 12, 20, 24, 28, 32):
        yield aim(f"button-{b}", button=b)
    yield aim("module-return", "paint ", offset=2, move="5j12l")
    yield aim("no-dirs", options="show_directory=false")
    yield aim(
        "custom", options='separator="→"\n[plugin_config.barbecue.icons.overrides]\nstruct="◇"'
    )
    yield aim("multi", options='separator=" ⬡ "')
    yield aim(
        "kind-override", options='[plugin_config.barbecue.icons.overrides]\nstruct="大"', offset=-2
    )
    yield aim("wide-file", path="文件/界.rs")
    yield aim("decomposed-file", path="répertoire/café.rs")
    yield aim("unicode-id", "日", symbols=[sym("🙂::日")], move="2j8l")
    for i in [0, 1, 2]:
        word = "Z" * 74 + "last"
        node = sym(word)
        node["selectionRange"] = region((1, 11), (1, 14))
        yield aim(f"truncated-{i}", "…", offset=i, width=48, symbols=[node])
    for col in (1, 2, 3, 4, 5):
        node = sym("scope")
        node["selectionRange"] = region((3, col), (3, col))
        yield aim(f"selection-{col}", "scope", symbols=[node])
    node = sym("flat")
    yield aim(
        "flat",
        "flat",
        symbols=[dict(name="flat", kind=12, location=dict(uri="$uri", range=node["range"]))],
    )


def repeated(exe, worker, kind):
    c = aim(kind)
    with opened(exe, c, worker) as (root, run):
        ready(root, run, c)
        if kind == "insert":
            send(run, "i")
            wait(run, lambda s: "INSERT" in s[-2])
        frames = [stable(run, c)]
        for label, position in [("draw", "3:12"), ("Box", "2:12"), ("paint ", "1:5")]:
            text = frames[-1]["trail"]["text"]
            x = cells(text[: text.index(label)]) + 1
            mouse(run, x)
            mouse(run, x, suffix="m")
            wait(run, lambda s: s[-2].endswith(" " + position))
            frames.append(stable(run, c))
        if kind == "insert":
            keys(run, ["Escape"])
            wait(run, lambda s: "NORMAL" in s[-2])
        require(not (root / "request-2").exists(), "unexpected outline request")
        return dict(name=kind, frames=frames)


def execute(exe, vm):
    with ThreadPoolExecutor(max_workers=3) as pool:
        result = list(pool.map(lambda c: record(exe, c, vm), cases()))
        result.extend(pool.map(lambda n: repeated(exe, vm, n), ("repeat", "insert")))
    return result


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    checks = {}
    first = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        result = execute(exe, vm)
        if first is None:
            first = result
        compare(first, result)
        checks[mode] = [r["name"] for r in result]
        print(mode, len(result), "additional press comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(checks, indent=2) + "\n")
