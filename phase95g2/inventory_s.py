"""Repeat the 13-plugin check, accepting only the expected change to cool_search."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_s import host, fixed, verify, require
from reference_s import ROOT, WORK, PROFILES, record, public
import diagnostics
from inventory_g import ENTRIES, reference_probe, candidate


def check(scored):
    fixed()
    info = json.loads((WORK / ("verified.json" if scored else "public.json")).read_bytes())
    verify(info)
    # G.1 deliberately pinned the original rejection. Check the remaining
    # plugins against that receipt without rewriting the earlier assertion.
    prior = json.loads((ROOT / "reports/phase-9.5-g-1/inventory.json").read_bytes())["plugins"]
    require(prior.keys() == ENTRIES.keys() and len(prior) == 13, "bundle drift")
    diag = json.loads((WORK / "diagnostics.json").read_bytes())
    require(diag["sources"] == diagnostics.inputs(), "diagnostic drift")
    results = {}
    for name, old in prior.items():
        for mode in PROFILES:
            require(reference_probe(name, mode) == old["red"], name + " original result changed")
        expected = "registered" if name == "cool_search" else old["load_diagnostic"]
        require(diag["results"][name] == expected, "unexpected registration: " + name)
        results[name] = dict(load=expected, tests=len(old["red"]["tests"]), terminal={})
    control = next(public())
    for mode in host.MODES:
        exe = host.program(mode)
        worker = host.worker(mode)

        def run(name):
            if name == "cool_search":
                frames = record(exe, control, worker)["frames"]
                painted = [any("m" in ink or "M" in ink for _, ink in f["body"]) for f in frames]
                require(
                    painted == [True, True, False, True, True, False], "missing search lifecycle"
                )
                return "highlight, clear, repeat and clear"
            old = prior[name]
            outcome = candidate(name, old["red"]["primary"], exe, worker)
            require(outcome == old["terminal"][mode], "changed outcome: " + name)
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
