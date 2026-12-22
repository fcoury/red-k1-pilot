"""Check the maintained compatibility register against the pinned Red host API."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REF = ROOT / "reference"
PIN = "705bf1bd203f49d99aeedd9468bad19a1ffa54bd"
TABLE = HERE / "coverage.tsv"
HEADER = ["kind", "name", "binding", "batch", "status", "evidence"]


def entries():
    schema = "src/plugin/host_api.json"
    data = json.loads(subprocess.check_output(["git", "-C", REF, "show", f"{PIN}:{schema}"]))
    if data["version"] != "0.23.0":
        raise ValueError("unexpected API version")
    for item in data["calls"]:
        yield "call", item["name"], item["lua"]
    for event in data["events"]:
        yield "event", event, event
    for item in data["lua_helpers"]:
        yield "helper", item["name"], item["name"]


def check(require_full=False):
    expected = set(entries())
    counts = Counter()
    with TABLE.open() as stream:
        reader = csv.reader(stream, delimiter="\t")
        if next(reader) != HEADER:
            raise ValueError("unexpected header")
        for kind, name, binding, batch, status, evidence in reader:
            key = kind, name, binding
            if key not in expected:
                raise ValueError(f"duplicate or unexpected entry {key}")
            expected.remove(key)
            if batch not in set("BCDEF") | {"A", "A+B"}:
                raise ValueError(f"unassigned {name}")
            if status not in ("open", "partial", "verified"):
                raise ValueError(f"unknown status for {name}")
            if status != "open" and (not evidence or not (ROOT / evidence).is_file()):
                raise ValueError(f"missing evidence for {name}")
            counts[kind, status] += 1
    if expected:
        raise ValueError(f"missing entries {sorted(expected)}")
    for kind in ("call", "event", "helper"):
        print(kind, {s: counts[kind, s] for s in ("open", "partial", "verified")})
    if require_full and any(status != "verified" and n for (_, status), n in counts.items()):
        raise SystemExit("Phase 9.5 coverage is incomplete")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--require-full", action="store_true")
    check(parser.parse_args().require_full)
