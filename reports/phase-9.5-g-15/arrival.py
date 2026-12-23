"""Distinguish the initial split from the original plugin's later publication."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g15"))
from review_panes import visits
from reference_panes import PROFILES, red, opened, perform, rows


def observe(profile):
    fixture = next(c for c in visits() if c["name"] == "vsplit-return")
    observations = []
    for _ in range(6):
        with opened(red(profile), fixture) as (_, term):
            start = time.monotonic()
            perform(term, fixture["steps"][0])
            previous = None
            frames = []
            while time.monotonic() - start < 4:
                screen = rows(term)
                if "b.md" in screen[0] and "a.rs" in screen[0]:
                    stage = "pair"
                elif "B_01" in screen[0]:
                    stage = "second body at row zero"
                else:
                    stage = "waiting"
                if stage != previous:
                    frames.append((stage, round(time.monotonic() - start, 3)))
                previous = stage
                if stage == "pair" and "B_01" in screen[1]:
                    break
                time.sleep(0.013)
            else:
                raise ValueError("missing second bar")
            observations.append(frames)
    return profile, observations


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        print(json.dumps(dict(pool.map(observe, PROFILES)), indent=2))
