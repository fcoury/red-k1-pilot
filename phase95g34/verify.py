"""Bind the existing comparison and scoring loop to real disposable repositories."""

import json
import runpy
import sys
from dashboard import HERE, ROOT, WORK, public, variants, record, dashboard

sys.path.insert(0, str(ROOT / "phase95g33"))
prior = runpy.run_path(str(ROOT / "phase95g33/verify.py"))
runner = prior["runner"]
runner.fixed()
runner.HERE, runner.WORK = HERE, WORK
runner.BASE, runner.TRACE = HERE / "baseline-v2.json", HERE / "visible.jsonl"
runner.public, runner.variants, runner.record = public, variants, record


def guard():
    return {
        str(p.relative_to(ROOT)): runner.digest(p.read_bytes())
        for p in [
            HERE / "contract.md",
            HERE / "dashboard.py",
            HERE / "verify.py",
            ROOT / "phase95g33/verify.py",
            ROOT / "phase95g31/check.py",
            ROOT / "reference/src/plugin/lua/fixture.rs",
        ]
    }


def challenge(rows):
    count = prior["challenge"](rows)
    for extra in (
        "Git status failed",
        "Git status stale: failure",
        "Loading diff…",
        "extra.txt  D",
    ):
        try:
            dashboard(
                ["Git", rows[0]["branch"], "Working tree clean", extra, "q/Esc close  j/k move"]
            )
        except ValueError:
            count += 1
            continue
        raise AssertionError("accepted extra workspace message")
    return count


def freeze():
    assert not runner.BASE.exists()
    data = dict(
        inputs=guard(),
        cohort=(WORK / "cohort-v2").read_text(),
        seed="6511bb1e30d8700303b4d2489af616e8b04aa4fe3ffe95707e45bd06df45dc41",
    )
    for label, cases in (("public", public()), ("reserved", runner.reserved(data))):
        expected = None
        for profile in runner.PROFILES:
            for _ in range(2):
                rows = runner.run(runner.red(profile), None, cases)
                if expected is None:
                    expected = rows
                runner.compare(expected, rows)
            print(profile, label, len(cases), "twice", flush=True)
        if label == "public":
            bad = record(runner.red("release"), cases[0], mutant=True)
            assert bad["rows"] != expected[0]["rows"]
            data["faults"] = runner.challenge(expected)
            trace = b"".join(runner.encode(row) + b"\n" for row in expected)
            data["trace"] = runner.digest(trace)
        data[label] = runner.receipts(cases, expected)
    assert runner.TRACE.read_bytes() == trace
    runner.BASE.write_text(json.dumps(data, indent=2) + "\n")
    runner.fixed()


runner.guard, runner.challenge = guard, challenge
if __name__ == "__main__":
    if "--freeze" in sys.argv:
        freeze()
    else:
        runner.check("--score" in sys.argv)
