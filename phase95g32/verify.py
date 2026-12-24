"""Bind G.31's comparison runner to the export/exit/restart cases in this batch."""

import importlib.util
import json
import sys
from roundtrip import HERE, ROOT, WORK, session, public, variants, record

spec = importlib.util.spec_from_file_location("panel_runner", ROOT / "phase95g31/check.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.fixed()
session.fixed()
runner.HERE, runner.WORK = HERE, WORK
runner.BASE, runner.TRACE = HERE / "baseline.json", HERE / "visible.jsonl"
runner.public, runner.variants, runner.record = public, variants, record


def guard():
    files = [HERE / n for n in ("contract.md", "roundtrip.py", "verify.py")]
    files.extend(ROOT / "phase95g31" / n for n in ("check.py", "restore_panel.py", "baseline.json"))
    return {str(p.relative_to(ROOT)): runner.digest(p.read_bytes()) for p in files}


runner.guard = guard


def freeze():
    assert not runner.BASE.exists() and not runner.TRACE.exists()
    data = dict(
        inputs=guard(),
        cohort=(WORK / "cohort").read_text(),
        seed="0ed87e83ae7eb18219b7d79f1795379e0e5fad10bff212d248b54cd4acb987f5",
    )
    for label, cases in (("public", public()), ("reserved", runner.reserved(data))):
        expected = None
        for profile in runner.PROFILES:
            for _ in range(2):
                results = runner.run(session.red(profile), None, cases)
                if expected is None:
                    expected = results
                runner.compare(expected, results)
            print(label, profile, len(cases), "twice", flush=True)
        if label == "public":
            assert not record(session.red("release"), cases[0], mutant=True)["panel"]
            data["faults"] = runner.challenge(expected)
            trace = b"".join(runner.encode(row) + b"\n" for row in expected)
            data["trace"] = runner.digest(trace)
        data[label] = runner.receipts(cases, expected)
    assert guard() == data["inputs"]
    runner.TRACE.write_bytes(trace)
    runner.BASE.write_text(json.dumps(data, indent=2) + "\n")
    runner.fixed()


if __name__ == "__main__":
    if "--freeze" in sys.argv:
        freeze()
    else:
        runner.check("--score" in sys.argv)
