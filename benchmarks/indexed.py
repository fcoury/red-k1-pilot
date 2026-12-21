"""Optional Rust dense-index control. Do not replace the frozen Rust score."""

from pathlib import Path
import json
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase2"))
from build import HERE, WORK, compile_rust, sha
from cases import workload
from harness import compare, replay, words
from freeze import fixed


def main():
    fixed()
    timing = json.loads((WORK / "timing.json").read_text())
    source = (HERE / "oracle.rs").read_text()
    control = Path(__file__).with_name("indexed.rs").read_text()
    path = WORK / "reference/indexed.rs"
    path.write_text(
        source[: source.index("fn raw(")] + control + "\n" + source[source.index("fn query(") :]
    )
    binary = WORK / "release/indexed"
    compile_rust("release", path, binary)
    label, op, text, queries = workload()
    # First validate the index against all raw visible queries without timing.
    from cases import visible

    checks = [c for c in visible() if c[1] == 1]
    compare(replay(WORK / "release/oracle", checks)[0], replay(binary, checks)[0])
    cases = [(f"{label}-{i}", op, text, queries) for i in range(120)]
    rows, _ = replay(binary, cases)
    for _, _, out in rows:
        if sha(words(out[1:])) != timing["answers_sha256"]:
            raise ValueError("control differs")
    times = [row[2][0] for row in rows[20:]]
    report = {
        "source": sha(control.encode()),
        "binary": sha(binary.read_bytes()),
        "workload": timing["input_sha256"],
        "warmups": 20,
        "samples_ns": times,
        "median_ns": statistics.median(times),
        "p95_ns": sorted(times)[94],
    }
    (WORK / "indexed.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Supplementary indexed Rust p95", report["p95_ns"], "ns")


if __name__ == "__main__":
    main()
