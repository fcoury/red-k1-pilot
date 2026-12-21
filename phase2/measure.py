"""Time one frozen workload. Validate all 120 vectors including warmups."""

import json
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import WORK, sha
from check import snapshot
from freeze import fixed
from cases import workload
from harness import compare, replay, witnesses, words


def measure():
    receipt = fixed()
    verified = json.loads((WORK / "verified.json").read_text())
    if snapshot() != verified["sources"]:
        raise RuntimeError("source changed after verification")
    rust = WORK / "release/oracle"
    k1 = WORK / "release/text"
    if sha(rust.read_bytes()) != verified["oracles"]["release"]:
        raise RuntimeError("reference executable changed")
    if sha(k1.read_bytes()) != verified["builds"]["release"]["sha256"]:
        raise RuntimeError("K1 executable changed")
    label, op, text, queries = workload()
    inputs = [(f"{label}-{i}", op, text, queries) for i in range(120)]
    results = {
        "input_sha256": receipt["workload"],
        "utf8_bytes": len(text.encode()),
        "queries": len(queries),
        "warmups": 20,
        "measurements": 100,
    }
    reference = None
    for name, program in [("rust", rust), ("k1", k1)]:
        rows, _ = replay(program, inputs)
        if reference is None:
            reference = rows
            witnesses(inputs, reference)
        compare(reference, rows)
        for case, _, values in rows:
            if values[1:] != reference[0][2][1:]:
                raise ValueError(case)
        samples = [values[0] for _, _, values in rows[20:]]
        p95 = sorted(samples)[94]
        if not p95:
            raise ValueError(f"insufficient clock resolution in {name}")
        results[name] = {
            "binary": sha(program.read_bytes()),
            "p95_ns": p95,
            "median_ns": statistics.median(samples),
            "samples_ns": samples,
        }
        print(name, "p95", p95, "ns")
    results["answers_sha256"] = sha(words(reference[0][2][1:]))
    results["ratio"] = results["k1"]["p95_ns"] / results["rust"]["p95_ns"]
    results["passed"] = results["ratio"] <= 0.9
    (WORK / "timing.json").write_text(json.dumps(results, indent=2) + "\n")
    print("K1/Rust p95", results["ratio"])
    if not results["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    measure()
