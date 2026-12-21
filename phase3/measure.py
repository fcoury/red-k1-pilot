"""Score one fixed history and retain every sample. Do not select a faster rerun."""

import json
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import WORK
from check import executable, snapshot
from freeze import fixed, oracle
from cases import workload
from model import model
from harness import compare, commitment, replay, sha


def summarize(values):
    if len(values) != 120:
        raise ValueError("wrong sample count")
    samples = values[20:]
    p95 = sorted(samples)[94]
    if not p95:
        raise ValueError("clock resolution cannot measure p95")
    return {
        "warmups": 20,
        "warmup_ns": values[:20],
        "median_ns": statistics.median(samples),
        "p95_ns": p95,
        "samples_ns": samples,
    }


def measure():
    receipt = fixed()
    score = json.loads((WORK / "verified.json").read_bytes())
    if score["sources"] != snapshot():
        raise RuntimeError("source changed after scoring")
    steps = workload()
    expected = model(steps, 1)
    if commitment("dispersed", steps, expected, 1) != receipt["workload"]:
        raise ValueError("workload baseline changed")
    results = {"workload": receipt["workload"]}
    for name, binary, target in [
        ("rust", oracle("release"), score["oracles"]["release"]),
        ("k1", executable("release"), score["builds"]["release"]["sha256"]),
    ]:
        if sha(binary.read_bytes()) != target:
            raise RuntimeError(f"changed {name} executable")
        rows, stats = replay(binary, steps, 1)
        compare(expected, rows)
        edits = [stat for action, stat in zip(steps, stats, strict=True) if action[0] == 1]
        queries = [stat for action, stat in zip(steps, stats, strict=True) if action[0] == 7]
        info = {
            "binary": target,
            "edit": summarize([e[0] for e in edits]),
            "query": summarize([q[0] for q in queries]),
        }
        if name == "k1":
            if any(index == 0 or text < 1 << 20 for _, index, text, _ in stats):
                raise ValueError("invalid storage accounting")
            info["peak_index_bytes"] = max(s[1] for s in stats)
            info["peak_text_capacity"] = max(s[2] for s in stats)
            info["initial_index_bytes"] = stats[0][1]
            info["initial_text_capacity"] = stats[0][2]
            info["reindexed_bytes"] = [e[3] for e in edits[20:]]
            info["warmup_reindexed_bytes"] = [e[3] for e in edits[:20]]
            info["max_reindexed_bytes"] = max(info["reindexed_bytes"])
        print(
            name,
            "edit p95",
            info["edit"]["p95_ns"],
            "query p95",
            info["query"]["p95_ns"],
            flush=True,
        )
        results[name] = info
    k = results["k1"]
    results["thresholds"] = {
        "edit": k["edit"]["p95_ns"] < 1_000_000,
        "query": k["query"]["p95_ns"] < 1_000_000,
        "index": k["peak_index_bytes"] <= 4 * 1024**2,
        "text": k["peak_text_capacity"] <= 3 * 1024**2,
        "local_update": k["max_reindexed_bytes"] <= 65536,
    }
    results["passed"] = all(results["thresholds"].values())
    print(results["thresholds"])
    (WORK / "measurement.json").write_text(json.dumps(results, indent=2) + "\n")
    if not results["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    measure()
