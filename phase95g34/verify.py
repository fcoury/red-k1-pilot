"""Bind the existing comparison and scoring loop to real disposable repositories."""

import json
import runpy
import sys
from dashboard import HERE, ROOT, WORK, public, variants, record

sys.path.insert(0, str(ROOT / "phase95g33"))
prior = runpy.run_path(str(ROOT / "phase95g33/verify.py"))
runner = prior["runner"]
runner.fixed()
runner.HERE, runner.WORK = HERE, WORK
runner.BASE, runner.TRACE = HERE / "baseline.json", HERE / "visible.jsonl"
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


def freeze():
    assert not runner.BASE.exists() and not runner.TRACE.exists()
    data = dict(
        inputs=guard(),
        cohort=(WORK / "cohort").read_text(),
        seed="89a12e11c40f03cad10df24afdfd9a533c70dedcc2bf7570a221770fe05ac8d6",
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
    runner.TRACE.write_bytes(trace)
    runner.BASE.write_text(json.dumps(data, indent=2) + "\n")
    runner.fixed()


runner.guard = guard
if __name__ == "__main__":
    if "--freeze" in sys.argv:
        freeze()
    else:
        runner.check("--score" in sys.argv)
