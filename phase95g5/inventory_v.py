"""Repeat the 13-plugin check, accepting only the expected changes to viewport subscriptions."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_v import host, fixed, verify, require
from reference_x import record as capture, public as sessions
from reference_v import WORK, record as guides, public as views
from reference_s import ROOT, PROFILES, record, public
import diagnostics
from inventory_g import ENTRIES, reference_probe, candidate


def check(scored):
    fixed()
    info = json.loads((WORK / ("verified.json" if scored else "public.json")).read_bytes())
    verify(info)
    prior = json.loads((ROOT / "reports/phase-9.5-g-1/inventory.json").read_bytes())["plugins"]
    existing = json.loads((ROOT / "reports/phase-9.5-g-4/inventory.json").read_bytes())
    require(prior.keys() == ENTRIES.keys() and len(prior) == 13, "bundle drift")
    diag = json.loads((WORK / "diagnostics.json").read_bytes())
    require(diag["sources"] == diagnostics.inputs(), "diagnostic drift")
    results = {}
    for name, old in prior.items():
        for mode in PROFILES:
            require(reference_probe(name, mode) == old["red"], name + " original result changed")
        expected = existing[name]["load"]
        if name == "barbecue":
            expected = "unknown event window_bar:action:barbecue"
        if name in ("indent_guides", "inlay_hints"):
            # The diagnostic VM has no viewport permission. The actual
            # authorized run below separately checks the guide plugin.
            expected = diag["results"][name]
            require("nil value (local 'layout')" in expected, "unexpected ungranted snapshot")
        require(diag["results"][name] == expected, "unexpected registration: " + name)
        results[name] = dict(
            load="registered with viewport grant" if name == "indent_guides" else expected,
            tests=len(old["red"]["tests"]),
            terminal={},
        )
    control = next(public())
    for mode in host.MODES:
        exe = host.program(mode)
        worker = host.worker(mode)

        def run(name):
            if name == "indent_guides":
                screens = guides(exe, next(views()), worker)["screens"]
                require(
                    len(screens[0]["guides"]) == 7
                    and any(mark[3] for mark in screens[2]["guides"]),
                    "inactive guides",
                )
                return "drew guides and moved the active scope"
            if name == "session_restore":
                result = capture(exe, next(sessions()), worker)
                require(
                    [v["active"] for v in result["views"]] == ["b.txt"] * 3
                    and [b["path"] for b in result["snapshot"]["buffers"]] == ["b.txt"],
                    "unexpected dirty session entry",
                )
                return "saved clean subset and reopened through the unchanged script"
            if name == "cool_search":
                frames = record(exe, control, worker)["frames"]
                painted = [any("m" in ink or "M" in ink for _, ink in f["body"]) for f in frames]
                require(
                    painted == [True, True, False, True, True, False], "missing search lifecycle"
                )
                return "highlight, clear, repeat and clear"
            old = prior[name]
            outcome = candidate(name, old["red"]["primary"], exe, worker)
            require(outcome == existing[name]["terminal"][mode], "changed outcome: " + name)
            return outcome

        with ThreadPoolExecutor(max_workers=3) as pool:
            for name, answer in zip(prior, pool.map(run, prior), strict=True):
                results[name]["terminal"][mode] = answer
        print(mode, len(results), "plugin workflows checked", flush=True)
    verify(info)
    (WORK / "inventory.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    if "--diagnose" in sys.argv:
        diagnostics.WORK = WORK
        diagnostics.diagnose()
    else:
        check("--scored" in sys.argv)
