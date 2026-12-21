"""Coordinator only. Run after all builds and reference verification finish."""

import json
from pathlib import Path
import statistics
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage import HERE, TRIAL
from build import REF, check_source, digest
from cases import LIMIT
from compare import equal
from transport import Peer

WORKLOADS = {
    "small": ("hello, 👋\r\n" * 4).encode(),
    "boundary": ("x" * 131071 + "👋\r\nend").encode(),
    "multiline": (b"x" * 62 + b"\r\n") * 24576,
}


def compile_rust():
    check_source()
    dest = TRIAL / "timing"
    dest.mkdir(exist_ok=True, parents=True)

    def excerpt(path, first, last):
        lines = (REF / "src" / path).read_text().splitlines()
        return "\n".join(lines[first - 1 : last])

    definitions = "\n".join(
        [
            excerpt("main.rs", 45, 45),
            excerpt("session_ipc.rs", 18, 18),
            excerpt("unicode_utils.rs", 20, 25),
        ]
    )
    split = excerpt("main.rs", 1096, 1102)
    (dest / "reference.inc").write_text(
        definitions
        + "\nfn next(text: &str, start: usize) -> (usize, bool) {\n"
        + split
        + "\n(end, final_chunk)\n}\n"
    )
    append = excerpt("editor.rs", 2352, 2360).replace("crate::session_ipc::", "")
    append = append.replace("self.pending_paste.clear();", "self.clear();")
    append = append.replace("anyhow::bail!(", "return Err(format!(")
    append = append.replace(
        "MAX_PENDING_PASTE_BYTES\n                        );",
        "MAX_PENDING_PASTE_BYTES\n                        ));",
    )
    (dest / "append.inc").write_text("{\n" + append + "\n}\n")
    (dest / "bench.rs").write_bytes((HERE / "bench.rs").read_bytes())
    binary = dest / "rust-paste"
    subprocess.run(
        ["rustc", "--edition=2021", "-C", "opt-level=3", "-o", binary, dest / "bench.rs"],
        check=True,
    )
    return binary


def storage(binary, *args):
    with Peer(binary, *args) as proc:
        values = {}
        for name, op, payload, tag in [("cancel", "R", b"", "W"), ("overflow", "C", b"x", "E")]:
            full = proc.call("C", b"x" * LIMIT)
            equal(("W", LIMIT, b""), (full.tag, full.pending, full.body), "accepted pending")
            if full.reserved < full.pending:
                raise ValueError("counter omits live storage")
            after = proc.call(op, payload)
            equal((tag, 0), (after.tag, after.pending), name)
            if op == "C":
                equal(b"detach paste exceeds 16777216 bytes before completion", after.body, name)
            values[name] = {"full": full.reserved, "after": after.reserved}
    values["peak_rss_bytes"] = proc.rss
    return values


def summary(samples):
    ordered = sorted(samples)
    equal(100, len(ordered), "sample count")
    return {"median_ns": statistics.median(ordered), "p95_ns": ordered[94]}


def measure(rust, k1, name, data):
    expected = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    samples = {arm: {"component": [], "roundtrip": []} for arm in ("rust", "k1")}
    with Peer(rust) as left, Peer(k1) as right:
        peers = {"rust": left, "k1": right}
        for proc in peers.values():
            reply = proc.call("L", data)
            equal(("W", 0, b""), (reply.tag, reply.pending, reply.body), "preload")
        for i in range(120):
            for arm in (("rust", "k1") if i % 2 == 0 else ("k1", "rust")):
                reply = peers[arm].call("B")
                equal(("B", 0), (reply.tag, reply.pending), "timing result")
                equal(expected, reply.body[8:], f"{name}/{arm} normalized bytes")
                ns = int.from_bytes(reply.body[:8], "little")
                # Two reads within one macOS clock tick may produce zero.
                # Keep these samples and require a measurable p95 below.
                if ns > reply.roundtrip_ns:
                    raise ValueError(f"invalid {arm} duration {ns} ns")
                if i >= 20:
                    samples[arm]["component"].append(ns)
                    samples[arm]["roundtrip"].append(reply.roundtrip_ns)
    result = {
        arm: {key: summary(values) for key, values in measures.items()}
        for arm, measures in samples.items()
    }
    result["rust"]["peak_rss_bytes"] = left.rss
    result["k1"]["peak_rss_bytes"] = right.rss
    if any(result[arm]["component"]["p95_ns"] == 0 for arm in samples):
        raise ValueError("timer resolution insufficient to measure p95")
    ratio = result["k1"]["component"]["p95_ns"] / result["rust"]["component"]["p95_ns"]
    result.update(ratio=ratio, passed=ratio <= 1.10, input_bytes=len(data), sha256=digest(data))
    return result, samples


def main():
    rust = compile_rust()
    k1 = TRIAL / "bin/release/paste-k1"
    if not (TRIAL / "verified.json").exists():
        raise RuntimeError("complete the comparison matrix first")
    verified = json.loads((TRIAL / "verified.json").read_bytes())
    equal(verified["binaries"]["release/paste-k1"], digest(k1.read_bytes()), "optimized K1")
    measures = {
        "rust": storage(rust),
        "rust_drop": storage(rust, "--release-on-clear"),
        "k1": storage(k1),
    }
    equal(LIMIT, measures["rust"]["cancel"]["after"], "Rust capacity vs original")
    results, raw = {}, {}
    for name, data in WORKLOADS.items():
        results[name], raw[name] = measure(rust, k1, name, data)
        print(name, results[name], flush=True)
    memory_pass = measures["k1"]["cancel"]["after"] * 10 <= measures["rust"]["cancel"]["after"]
    record = {
        "rust_sha256": digest(rust.read_bytes()),
        "k1_sha256": digest(k1.read_bytes()),
        "storage": measures,
        "retention_passed": memory_pass,
        "timing": results,
        "passed": memory_pass and all(v["passed"] for v in results.values()),
    }
    for filename, obj in [("bench.json", record), ("samples.json", raw)]:
        (TRIAL / filename).write_text(json.dumps(obj, indent=2) + "\n")
    print("PASS" if record["passed"] else "FAIL", "operational thresholds", measures)
    if not record["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
