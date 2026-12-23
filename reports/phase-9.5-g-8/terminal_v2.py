"""Repeat all supplemental comparisons with complete frames for rapid navigation.

The original draft harness captured the first frame with row seven selected.
That is also an intermediate state in both key sequences. Preserve the original
inputs and compare the terminal only after its redraw has settled.
"""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g8"))
from regressions_z import (
    WORK,
    PROFILES,
    red,
    fixed,
    record,
    compare,
    opened,
    show,
    outline,
    settled,
    rows,
    keys,
    wait,
    showing,
    host,
    verify,
    require,
    more,
    navigation,
    edge,
    limits,
)


def rapid(exe, vm, mode):
    c = outline(mode, 65)
    with opened(exe, c, vm) as (root, run):
        show(root, run, c)
        settled(run, "")
        if mode == "page":
            run("send-keys", "-t", "pilot", "PageDown", "PageDown", "PageUp")
        else:
            keys(run, ["Down"] * 8 + ["Up"])
        # Retain the original rapid inputs. Wait for stability, independent
        # of which row or page the editor chose.
        screen = rows(run)
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            time.sleep(0.12)
            next_screen = rows(run)
            if next_screen == screen:
                break
            screen = next_screen
        else:
            raise ValueError("unstable picker")
        visible = [m[0] for r in screen if "╴" in r and (m := re.search(r"item\d{4}", r))]
        require(
            any("›" in r and "╴" in r and "item0007" in r for r in screen), "wrong selected row"
        )
        require(len(visible) == 7, "expected a full page")
        keys(run, ["Enter"])
        wait(run, lambda s: not showing(s) and s[-2].rstrip().endswith(" 8:4"))
        return dict(name=mode, visible=visible, target=7)


def run(exe, vm=None):
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda c: record(exe, c, vm), more()))
    results.extend(rapid(exe, vm, mode) for mode in ("page", "scroll"))
    results.extend(navigation(exe, vm, mode) for mode in ("wide-64", "wide-65"))
    results.extend(edge(exe, c, vm) for c in limits())
    require(len(results) == 23, "missing checks")
    return results


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    raw = {}
    for m in PROFILES:
        raw["rust-" + m] = run(red(m))
        print("rust", m, len(raw["rust-" + m]), "complete", flush=True)
    reference = raw["rust-debug"]
    compare(reference, raw["rust-release"])
    for m in host.MODES:
        raw[m] = run(host.program(m), host.worker(m))
        compare(reference, raw[m])
        print(m, len(raw[m]), "terminal matches", flush=True)
    verify(info)
    fixed()
    for key, result in [
        ("limits", {"rust": reference[-2:], **{m: raw[m][-2:] for m in host.MODES}}),
        ("rapid", {m: v[-6:-4] for m, v in raw.items()}),
        ("regressions", {m: [c["name"] for c in raw[m]] for m in host.MODES}),
    ]:
        (WORK / (key + ".json")).write_text(json.dumps(result, indent=2) + "\n")
