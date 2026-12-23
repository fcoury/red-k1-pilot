"""Independent pane widths, focus direction, control modifiers and range boundaries."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_press import WORK, host, verify, fixed
from reference_press import PROFILES, red, record, compare
from cases_press import press, region, FIRST, OTHER


def more():
    for axis in ("vsplit", "split"):
        for side in (0, 1):
            for offset in (-3, -2, -1, 0, 2, 3):
                yield press(f"{axis}-{side}-{offset}", axis, side=side, offset=offset, width=93)
            yield press(f"{axis}-{side}-shared-method", axis, side=side, same=True, part="method")
            yield press(
                f"{axis}-{side}-plain",
                axis,
                side=side,
                same=True,
                options="nerd_font=false",
                light=True,
            )
            yield press(f"{axis}-{side}-module", axis, side=side, part="module", width=109)
    for b in [2, 4, 8, 12, 20, 24, 28, 32]:
        yield press(f"button-{b}", button=b)
    yield press("blank", "split", part="cell", offset=74)
    yield press("directory", "split", part="cell", offset=1)
    yield press(
        "custom",
        "split",
        options='separator=">"\n[plugin_config.barbecue.icons.overrides]\nstruct="界"',
        offset=-2,
    )
    yield press("hidden", options="show_directory=false")
    yield press("combining", other=("scale", "Pén", "move", "line", "task"), offset=1)
    yield press("wide", other=("scale", "画具", "move", "line", "task"), offset=3)
    for offset in (0, 1, 2, 15):
        yield press(
            f"clipped-{offset}",
            part="cell",
            offset=offset,
            width=48,
            other=("M", "P", "Z" * 40, "S", "F"),
        )
    for side in (0, 1):
        c = press(f"utf16-{side}", "split", side=side, part="free")
        node = c["symbols"][OTHER if side else FIRST][1]
        node["range"] = region((8, 0), (9, 9))
        node["selectionRange"] = region((9, 5), (9, 9))
        c["move"] = "8j4l"
        yield c


def execute(exe, vm):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda c: record(exe, c, vm), more()))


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
        print(mode, len(result), "extra click comparisons passed", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(checks, indent=2) + "\n")
