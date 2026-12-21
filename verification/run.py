"""Replay the pinned Phase 0 cases. Only --freeze writes the initial specification."""

import argparse
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
import tempfile
import time

# The managed Python environment omits the script directory from sys.path.
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import wire
from build import HERE, LOCK, MODES, PIN, ROOT, WORK, check_source, digest, git
from cases import encode, sandbox, scenarios
from checks import check_core, check_wire
from compare import canonical, challenge, compare, equal, read

GOLDEN = ROOT / "specification/rust.jsonl"
MANIFEST = ROOT / "specification/visible.json"
HASHES = ROOT / "specification/protected.sha256"
RUNS = WORK / "runs"


def write_rows(path, rows):
    path.write_bytes(b"".join(encode(row) + b"\n" for row in rows))


def compact(value):
    # Preserve exact bytes by digest for long strings, including each sender fragment.
    if isinstance(value, str) and len(value.encode()) > 256:
        data = value.encode()
        return {"utf8_bytes": len(data), "sha256": digest(data)}
    if isinstance(value, list):
        return [compact(item) for item in value]
    if isinstance(value, dict):
        if "lines" in value and "cursor" in value and "revision" in value:
            return {
                "revision": value["revision"],
                "cursor": value["cursor"],
                "rows": [line["row"] for line in value["lines"]],
                "frame_sha256": digest(encode(value)),
            }
        return {key: compact(item) for key, item in value.items()}
    return value


def probe(binary, root, env, actions):
    res = subprocess.run(
        [binary], input=encode(actions), capture_output=True, cwd=root, env=env, timeout=90
    )
    if res.returncode:
        raise RuntimeError(f"probe exit {res.returncode}: {res.stderr.decode()[-1500:]}")
    return json.loads(res.stdout)


def execute(mode, name, actions):
    folder = WORK / "bin" / mode
    with tempfile.TemporaryDirectory(prefix="rkp-", dir="/private/tmp") as temp:
        root = Path(temp)
        env = sandbox(root)
        if isinstance(actions, str):
            result = wire.run(folder / "red", root, env, actions)
        else:
            result = probe(folder / "pilot-probe", root, env, actions)
        result["disk"] = (root / "fixture.txt").read_bytes().decode()
        metrics = []
        if isinstance(actions, str):
            check_wire(actions, result)
        else:
            check_core(name, actions, result)
            for item in [result["initial"], *result["steps"]]:
                metrics.append(item["state"].pop("reserved_bytes"))
        row = {
            "id": name,
            "status": "ran",
            "directory": temp,
            "fixture": str(root / "fixture.txt"),
            "input_sha256": digest(encode(actions)),
            **compact(result),
        }
        return row, metrics


def protected():
    files = (
        list(HERE.glob("*.py"))
        + list(HERE.glob("*.rs"))
        + [
            ROOT / "MIGRATION.md",
            ROOT / "AGENTS.md",
            ROOT / "specification/contract.md",
            *[p for p in (MANIFEST, GOLDEN, ROOT / "specification/held-out.json") if p.exists()],
        ]
    )
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sorted(files)}


def protected_manifest(files):
    return "".join(f"{value}  {path}\n" for path, value in files.items())


def manifest(cases):
    return [
        {
            "id": name,
            "driver": "wire" if isinstance(a, str) else "core",
            "input_sha256": digest(encode(a)),
        }
        for name, a in cases
    ]


def tools():
    def version(*cmd):
        return subprocess.check_output(cmd, text=True).strip()

    hardware = version("/usr/sbin/system_profiler", "SPHardwareDataType", "-detailLevel", "mini")
    info = {
        "system": platform.system(),
        "macos": platform.mac_ver()[0],
        "machine": platform.machine(),
        "cpu": next((s.strip() for s in hardware.splitlines() if "Chip:" in s), "unavailable"),
        "python": platform.python_version(),
        "rust": version("rustc", "-Vv"),
        "cargo": version("cargo", "-V"),
        "sdk": version("xcrun", "--show-sdk-version"),
        "source": PIN,
        "tree": git("rev-parse", "HEAD^{tree}"),
        "lock_sha256": LOCK,
    }
    # K1 is only inventoried in Phase 0. A Rust-only replay needs no compiler installation.
    distribution = Path(os.environ.get("K1_HOME", "/opt/homebrew/share/k1/v2026.12.02"))
    if (distribution / "bin/k1").is_file():
        info["k1_sha256"] = digest((distribution / "bin/k1").read_bytes())
        modules = {
            str(p.relative_to(distribution)): digest(p.read_bytes())
            for p in (distribution / "modules").rglob("*.k1")
        }
        info["k1_module_files"] = len(modules)
        info["k1_modules_sha256"] = digest(encode(modules))
    return info


def one_pass(mode, iteration, cases):
    start = time.monotonic()
    label = f"{mode}-{iteration}"
    rows, metrics, failed = [], {}, []
    for name, actions in cases:
        try:
            row, values = execute(mode, name, actions)
            rows.append(row)
            if values:
                metrics[name] = values
        except Exception as error:
            reason = f"{type(error).__name__}: {error}"
            print(f"{label} FAIL {name} {reason}", flush=True)
            failed.append(name)
            rows.append({"id": name, "status": "failed", "reason": reason})
    write_rows(RUNS / f"{label}.jsonl", rows)
    (RUNS / f"{label}-capacity.json").write_text(json.dumps(metrics, indent=2) + "\n")
    counts = {
        "passed": len(cases) - len(failed),
        "failed": len(failed),
        "skipped": 0,
        "seconds": round(time.monotonic() - start, 2),
    }
    print(label, counts, flush=True)
    if failed:
        raise RuntimeError(f"{label} has failed cases: {failed}")
    return rows, counts, metrics


def run(freeze, smoke):
    check_source()
    RUNS.mkdir(exist_ok=True, parents=True)
    cases = list(scenarios())
    if smoke:
        one_pass("debug", "smoke", cases)
        return
    inputs = manifest(cases)
    if freeze:
        if MANIFEST.exists() or GOLDEN.exists() or HASHES.exists():
            raise RuntimeError("existing baseline protected, use the verification command")
    else:
        if HASHES.read_text() != protected_manifest(protected()):
            raise RuntimeError("protected inputs changed, verify specification/protected.sha256")
        equal(json.loads(MANIFEST.read_bytes()), inputs, "corpus")
    info = {"tools": tools(), "profiles": {}, "protected": protected(), "binaries": {}}
    for mode in MODES:
        for binary in ("red", "pilot-probe"):
            path = WORK / "bin" / mode / binary
            info["binaries"][f"{mode}/{binary}"] = digest(path.read_bytes())
    reference = None if freeze else read(GOLDEN)
    for mode in MODES:
        for iteration in (1, 2):
            label = f"{mode}-{iteration}"
            rows, counts, metrics = one_pass(mode, iteration, cases)
            if reference is None:
                reference = rows
            compare(reference, rows)
            counts["cancel_reserved_bytes"] = metrics["P06-cancel"][3]
            counts["overflow_reserved_bytes"] = metrics["P06-overflow"][3]
            counts["trace_sha256"] = digest(encode([canonical(row) for row in rows]))
            info["profiles"][label] = counts
    info["challenges"] = challenge(reference)
    check_source()
    equal(info["protected"], protected(), "protected files")
    if freeze:
        # Use a stable synthetic fixture root in the checked-in transcript.
        clean = [
            dict(canonical(row), directory="/fixture", fixture="/fixture/fixture.txt")
            for row in reference
        ]
        compare(reference, clean)
        write_rows(GOLDEN, clean)
        MANIFEST.write_text(json.dumps(inputs, indent=2) + "\n")
        info["protected"] = protected()
        HASHES.write_text(protected_manifest(info["protected"]))
    (RUNS / "summary.json").write_text(json.dumps(info, indent=2) + "\n")
    print("PASS: all profiles match and comparator rejected the injected faults")


if __name__ == "__main__":
    os.environ.pop("NO_COLOR", None)
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument(
        "--freeze", action="store_true", help="create first golden trace after all checks pass"
    )
    options.add_argument(
        "--smoke", action="store_true", help="one unscored debug pass for harness development"
    )
    args = parser.parse_args()
    run(args.freeze, args.smoke)
