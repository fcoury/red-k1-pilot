"""Additional progress journeys and deadline checks in both editors."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_p import SPIN, case, step
from reference_p import (
    WORK,
    PROFILES,
    red,
    fixed,
    opened,
    deliver,
    record,
    original,
    wait,
    rows,
    compare,
)
from verify_p import host, verify, require


def more():
    first = step("begin", "Indexing", title="Indexing")
    other = step("begin", "Checking", 8, title="Checking")
    yield case(
        "empty-token",
        step("begin", "Empty", "", title="Empty"),
        other,
        step("end", "Finished", "", message="Finished"),
    )
    for label, n in [("zero-pad", "049"), ("signed", "+50"), ("trailing", "50.")]:
        yield case(label, step("begin", "First", title="First", percentage=n))
    for length in (4081, 4082, 4096):
        yield case(
            f"composed-{length}",
            first,
            step("begin", "…", 8, title="X" * length),
            step("end", "FINISH", message="FINISH"),
            step("begin", "Next", 3, title="Next"),
        )
    yield case("zero", step("begin", "Zero", 0, title="Zero"), step("end", "✔", 0))
    yield case("numeric-string", first, step("report", "75%", percentage="75"))
    yield case("unicode-clip", first, step("report", "…", message="abcdefghij" * 7 + "雪"))
    yield case("long-title", step("begin", "…", title="abcdefghij" * 9))
    yield case(
        "multiple-finish",
        first,
        other,
        step("end", "Indexed", message="Indexed"),
        step("end", "✔", 8),
    )
    yield case("report-restart", first, step("end", "✔"), step("report", "More", message="More"))
    yield case("rename-at-end", first, step("end", "Finished", title="Finished", percentage=100))
    yield case("active-light", first, other, step("report", "Sort", 8, message="Sort"), light=True)
    yield case(
        "narrow", first, dict(resize=[52, 13]), step("report", "…", message="abcdefghij" * 9)
    )
    yield case(
        "token-spaces", step("begin", "Block", "a b", title="Block"), step("end", "✔", "a b")
    )
    yield case("title-only", first, step("report", "New title", title="New title", percentage=4))
    yield case(
        "reverse-tokens",
        first,
        other,
        step("report", "Moved", message="Moved"),
        step("begin", "Third", "3", title="Third"),
    )


def ordering(exe, vm=None):
    with opened(exe, case("mixed-burst"), vm) as (root, run):
        report = dict(token=1, value=dict(kind="report", message="Before"))
        begin = dict(token=2, value=dict(kind="begin", title="After"))
        deliver(root, 0, report, begin)
        screen = wait(run, lambda s: "Before" in "".join(s[-5:-3]) and "After" in "".join(s[-5:-3]))
        together = [r.strip() for r in screen[-5:-3]]
        require(together == ["Before", "In progress... After"], f"same burst {together}")
        deliver(root, 1, dict(report, token=3))
        wait(run, lambda s: "Before" in s[-6])
        deliver(root, 2, dict(begin, token=4))
        screen = wait(run, lambda s: "After" in s[-7])
        separate = [r.strip() for r in screen[-7:-5]]
        require(separate == together[::-1], "separate deliveries")
        return dict(together=together, separate=separate)


def lifecycle(exe, vm=None):
    with opened(exe, case("timers"), vm) as (root, run):
        deliver(root, 0, dict(token=1, value=dict(kind="begin", title="First")))
        frame = wait(run, lambda s: "First" in s[-4])
        first_icon = frame[-3].rstrip()[-1]
        require(first_icon in SPIN, "no spinner")
        wait(run, lambda s: s[-3].rstrip()[-1:] in SPIN and s[-3].rstrip()[-1:] != first_icon)
        deliver(root, 1, dict(token=1, value=dict(kind="end", message="Done")))
        wait(run, lambda s: "✔" in s[-3] and "Done First" in s[-4])
        start = time.monotonic()
        deliver(root, 2, dict(token=1, value=dict(kind="begin", title="Again")))
        wait(run, lambda s: "Again" in s[-4])
        deliver(root, 3, dict(token="second", value=dict(kind="end", message="Other")))
        wait(run, lambda s: "Other" in s[-5] and "Again" in s[-4])
        wait(run, lambda s: "Other" not in s[-5] and "Again" in s[-4])
        elapsed = time.monotonic() - start
        require(2.7 < elapsed < 5.5, "completion delay")
        require("Again" in rows(run)[-4] and "✔" not in rows(run)[-3], "reused timer")
        deliver(root, 4, dict(token=1, value=dict(kind="end")))
        wait(run, lambda s: "✔" in s[-3])
        start = time.monotonic()
        wait(run, lambda s: not s[-4].strip() and not s[-3].strip())
        clear = time.monotonic() - start
        require(2.7 < clear < 5.5, "last item deadline")
        return dict(reuse_ms=round(elapsed * 1000), clear_ms=round(clear * 1000))


def exercise(exe, vm, group):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(lambda c: record(exe, c, vm), group))


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    group = list(more())
    a, b = [original(m, group) for m in PROFILES]
    compare(a, b)
    results = {}
    for mode in host.MODES:
        compare(a, exercise(host.program(mode), host.worker(mode), group))
        results[mode] = [c["name"] for c in group]
        print(mode, len(group), "extra terminal matches", flush=True)
    modes = {
        **{"rust-" + m: (red(m), None) for m in PROFILES},
        **{m: (host.program(m), host.worker(m)) for m in host.MODES},
    }
    order = {mode: ordering(*pair) for mode, pair in modes.items()}
    with ThreadPoolExecutor(max_workers=3) as pool:
        data = dict(
            zip(modes, pool.map(lambda pair: lifecycle(*pair), modes.values()), strict=True)
        )
    verify(info)
    print(len(data), "animation, timer and expiration probes passed")
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
    (WORK / "timers.json").write_text(json.dumps(data, indent=2) + "\n")
    (WORK / "ordering.json").write_text(json.dumps(order, indent=2) + "\n")
