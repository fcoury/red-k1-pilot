"""Sample each page separately and require two consecutive identical screens."""

from pathlib import Path
import json
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g8"))
from reference_z import (
    WORK,
    PROFILES,
    fixed,
    opened,
    outline,
    show,
    red,
    settled,
    rows,
    keys,
    wait,
    showing,
)
from verify_z import verify, host, require


def page(exe, vm=None):
    c = outline("page", 65)
    pages = []
    with opened(exe, c, vm) as (root, run):
        show(root, run, c)
        settled(run, "")
        for key in ("PageDown", "PageDown", "PageUp"):
            before = rows(run)
            run("send-keys", "-t", "pilot", key)
            seen = wait(run, lambda s: s != before)
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                time.sleep(0.07)
                current = rows(run)
                if current == seen:
                    break
                seen = current
            else:
                raise ValueError("unstable picker")
            visible = []
            selected = None
            for row in seen:
                if "╴" not in row:
                    continue
                num = int(re.search(r"item(\d{4})", row)[1])
                visible.append(num)
                if "›" in row:
                    selected = num
            require(
                len(visible) == 7 and visible == list(range(visible[0], visible[0] + 7)),
                "non-contiguous page",
            )
            pages.append(dict(key=key, rows=visible, selected=selected))
        keys(run, ["Enter"])
        wait(run, lambda s: not showing(s) and "8:4" in s[-2])
    return pages


if __name__ == "__main__":
    fixed()
    receipt = json.loads((WORK / "verified.json").read_bytes())
    verify(receipt)
    data = {"rust-" + m: page(red(m)) for m in PROFILES}
    for m in host.MODES:
        data[m] = page(host.program(m), host.worker(m))
    for m, frames in data.items():
        print(m, [(p["rows"][0], p["selected"], p["rows"][-1]) for p in frames])
        require(frames == data["rust-release"], "page mismatch")
    verify(receipt)
    (WORK / "paging.json").write_text(json.dumps(data, indent=2) + "\n")
