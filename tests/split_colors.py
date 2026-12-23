"""Check actual terminal backgrounds independently of the frozen split traces."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "phase95g17"))
from reference_press import opened, prepare, press, resize, focus, frame, WORK
from reference_chain import bar_style


def capture_row(run, row):
    # tmux carries SGR state across newlines. Capturing a single row forces
    # it to emit the starting colors even when the previous row used them.
    index = str(row)
    raw = run("capture-pane", "-p", "-e", "-S", index, "-E", index, "-t", "pilot")
    return bar_style(raw.rstrip("\n"))


def check(editor, worker, light, axis):
    case = press("background", axis, light=light)
    background = [250, 248, 247] if light else [16, 16, 20]
    with opened(editor, case, worker) as (root, run):
        prepare(root, run, case)
        for width, height in [(80, 24), (197, 77)]:
            if height != 24:
                resize(run, width, height)
                focus(run)
            current = frame(run, case)
            divider = current["divider"]
            headers = [0]
            if axis == "split":
                assert divider is not None
                headers.append(divider + 1)
            for row in headers:
                bar = capture_row(run, row)
                assert bar["colors"] and ".rs" in bar["text"]
                assert all(color[2] == background for color in bar["colors"]), (row, bar)
            line = capture_row(run, divider if axis == "split" else 1)
            column = line["text"].index("─" if axis == "split" else "│")
            color = next(c for c in reversed(line["colors"]) if c[0] <= column)
            assert color[2] == background, (axis, column, color)


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    for axis in ("split", "vsplit"):
        for light in (False, True):
            check(ROOT / "bin/red-k1", ROOT / "bin/red-k1-plugins", light, axis)
            print(axis, "light" if light else "dark", "passed before and after resize")
