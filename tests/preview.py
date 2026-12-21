"""Send the corrected keyboard journeys through the live Python terminal host."""

import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "phase6"), str(ROOT / "migration")]
from build import oracle
from harness import replay
from measure import read_until, terminal
from show import OPEN, END, paint
from phase65.trials import corrections


def main():
    cases = list(corrections(6))
    count = 0
    for case, (name, frames) in zip(cases, replay(oracle("release"), cases), strict=True):
        _, width, height, model, text, events = case
        args = ["--text", text]
        if model:
            args.append("--helix")
        previous = None
        with terminal(width, height, *args) as (master, _):
            for i, frame in enumerate(frames):
                expected, previous, _ = paint(frame, previous)
                if i:
                    os.write(master, events[i - 1].encode())
                else:
                    expected = OPEN + expected
                actual = read_until(master, END)
                if actual != expected:
                    raise ValueError(f"{name} after {i} keys did not match the Rust grid")
                count += 1
    print(
        f"{len(cases)} interactive sessions, {count} exact flushes and terminal restoration passed"
    )


if __name__ == "__main__":
    main()
