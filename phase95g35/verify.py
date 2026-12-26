"""Reuse the G.31 cohort, comparison and scoring operations for directory views."""

import json
import runpy
import sys
from tree import HERE, ROOT, WORK, red, public, variants, record

sys.path.insert(0, str(ROOT / "phase95g34"))
runner = runpy.run_path(str(ROOT / "phase95g34/verify.py"))["runner"]
runner.fixed()
runner.HERE, runner.WORK = HERE, WORK
runner.BASE, runner.TRACE = HERE / "baseline-v2.json", HERE / "visible-v2.jsonl"
runner.public, runner.variants, runner.record = public, variants, record
runner.challenge = runpy.run_path(str(ROOT / "phase95g31/check.py"))["challenge"]


def guard():
    paths = [HERE / n for n in ("contract.md", "tree.py", "verify.py")]
    paths += [
        ROOT / "reference/src/plugin/tree.rs",
        ROOT / "reference/src/buffer/directory.rs",
        ROOT / "phase95g34/verify.py",
        ROOT / "phase95g31/check.py",
    ]
    return {str(p.relative_to(ROOT)): runner.digest(p.read_bytes()) for p in paths}


def freeze():
    assert not runner.BASE.exists() and not runner.TRACE.exists()
    data = dict(
        inputs=guard(),
        cohort=(WORK / "cohort-v2").read_text(),
        seed="817ee7a94a0a8e3017d4852787c426837818408709a6a0e734700624a6ed696d",
    )
    for label, cases in (("public", public()), ("reserved", runner.reserved(data))):
        expected = None
        for profile in runner.PROFILES:
            for _ in range(2):
                results = runner.run(red(profile), None, cases)
                if expected is None:
                    expected = results
                runner.compare(expected, results)
            print(label, profile, len(cases), "twice", flush=True)
        if label == "public":
            runner.compare(
                list(map(json.loads, (HERE / "visible.jsonl").read_bytes().splitlines())),
                expected[:7],
            )
            assert expected[-2]["rows"][0][0][1] == ["file", "éclair.txt"]
            assert expected[-1]["rows"][0][0][1:] == [["file", "A│B.txt"], ["file", "▸z.txt"]]
            assert record(red("release"), cases[0], mutant=True)["rows"] != expected[0]["rows"]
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
