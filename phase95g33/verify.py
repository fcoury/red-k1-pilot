"""Use G.31's immutable receipts, cohorts, build guards and scoring loop."""

import json
import sys
from history import ROOT, HERE, WORK, public, variants, record
import importlib.util
from reference_g import fixed as bundles

spec = importlib.util.spec_from_file_location("runner", ROOT / "phase95g31/check.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.fixed()
bundles()
runner.HERE, runner.WORK = HERE, WORK
runner.BASE, runner.TRACE = HERE / "baseline-v2.json", HERE / "visible-v2.jsonl"
runner.public, runner.variants, runner.record = public, variants, record


def guard():
    paths = [HERE / n for n in ("history.py", "verify.py", "contract.md", "history.json")]
    paths += [ROOT / "phase95g31/check.py", ROOT / "reference/src/editor/edit_history.rs"]
    return {str(p.relative_to(ROOT)): runner.digest(p.read_bytes()) for p in paths}


def challenge(rows):
    first = rows[0]
    probes = [rows[:-1], rows[::-1], rows + [first]]
    for field, value in (
        ("rows", []),
        ("text", ["wrong"]),
        ("dirty", False),
        ("cursor", "9:9"),
        ("error", "wrong"),
    ):
        probes.append([dict(first, **{field: value}), *rows[1:]])
    for probe in probes:
        try:
            runner.compare(rows, probe)
        except ValueError:
            continue
        raise AssertionError("missed changed history")
    return len(probes)


runner.guard, runner.challenge = guard, challenge


def freeze():
    assert not runner.BASE.exists() and not runner.TRACE.exists()
    data = dict(
        inputs=guard(),
        cohort=(WORK / "cohort-v2").read_text(),
        seed="3f41022ea378207e4b9e281c0e0ec5a28556f2e345d03ee6b7e94eaf80bb004a",
    )
    for label, cases in (("public", public()), ("reserved", runner.reserved(data))):
        expected = None
        for mode in runner.PROFILES:
            for _ in range(2):
                rows = runner.run(runner.red(mode), None, cases)
                if expected is None:
                    expected = rows
                runner.compare(expected, rows)
            print(label, mode, len(cases), "twice", flush=True)
        if label == "public":
            assert expected[-2]["rows"][0][2] == ["@@ line 1 @@", "1 − first", "1 +", "2 + first"]
            assert expected[-1]["rows"][0][2][-1] == "1 + revert @@ line 49 @@"
            bad = record(runner.red("release"), cases[0], mutant=True)
            assert "wrong" in str(bad["rows"]) and bad != expected[0]
            data["faults"] = challenge(expected)
            trace = b"".join(runner.encode(r) + b"\n" for r in expected)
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
