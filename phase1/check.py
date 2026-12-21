"""Compare a frozen K1 draft against Phase 0. Only the coordinator runs --score."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage import TRIAL, HERE
from transport import Peer

import holdout
import run
import terminal
from build import MODES, ROOT, check_source, digest
from cases import encode, scenarios
from compare import compare, equal, index, read

sys.path.insert(0, str(ROOT / "migration"))
from layers import DRIVERS, layer_sources

SOURCE = DRIVERS / "paste"
PUBLIC = list(scenarios())
MODES_K1 = {"debug": ["--debug"], "release": ["--optimize"], "sanitize": ["--debug", "--sanitize"]}


def verify_protected():
    check_source()
    equal(run.HASHES.read_text(), run.protected_manifest(run.protected()), "Phase 0 hashes")
    equal(json.loads(run.MANIFEST.read_bytes()), run.manifest(PUBLIC), "visible input hashes")
    equal(
        "60aa4934fd47dc9497f44bfc3c16f8c0e454ac91eab87ff9ae33708ba05c2ed9",
        digest((HERE / "contract.md").read_bytes()),
        "Phase 1 agreement",
    )


def frozen_hashes():
    paths = [
        *layer_sources(SOURCE.name),
        SOURCE / "README.md",
        *HERE.glob("*.py"),
        *HERE.glob("*.rs"),
        HERE / "contract.md",
    ]
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sorted(paths)}


def private_cases():
    receipt = json.loads(holdout.RECEIPT.read_bytes())
    directory = holdout.STORE / receipt["cohort"]
    cases = json.loads((directory / "inputs.json").read_bytes())
    expected = json.loads((directory / "expected.json").read_bytes())
    equal(receipt["inputs"], run.manifest(cases), "held-out input commitments")
    equal(receipt["expected_sha256"], digest(encode(expected)), "held-out observations")
    return cases, index(expected)


def build_candidate():
    def names(block):
        return re.findall(r"^ok\s+candidate/(\S+)", block, re.MULTILINE)

    result = {}
    (TRIAL / "logs").mkdir(parents=True, exist_ok=True)
    for mode, flags in MODES_K1.items():
        dest = TRIAL / "bin" / mode
        dest.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=TRIAL) as d:
            path = Path(d) / "candidate"
            path.mkdir()
            for f in layer_sources(SOURCE.name):
                shutil.copy(f, path)
            with (TRIAL / "logs" / f"k1-{mode}.log").open("w") as log:
                for cmd in ("test", "build"):
                    subprocess.run(
                        ["k1", cmd, ".", *flags, "--no-cache"],
                        cwd=path,
                        check=True,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        timeout=100,
                    )
            shutil.copy2(path / ".k1-out/candidate", dest / "paste-k1")
        transcript = (TRIAL / "logs" / f"k1-{mode}.log").read_text()
        static, native = transcript.split("candidate static test results:")
        if (
            "6 passed, 0 failed" not in native
            or "9 passed, 0 failed, 0 skipped" not in native
            or "runtime error:" in transcript
            or "ERROR: AddressSanitizer" in transcript
        ):
            raise RuntimeError(f"unexpected K1 test results in {mode}")
        result[mode] = {"static": names(static), "native": names(native)}
        equal((6, 9), (len(names(static)), len(names(native))), "static and native test counts")
        print("Built and tested", mode, digest((dest / "paste-k1").read_bytes())[:12], flush=True)
    return result


def direct(binary, actions, expected):
    # Compare split kind, exact payload, completion, error and observed pending
    # length against the frozen Rust observations before invoking the host.
    steps = iter(expected["steps"])
    with Peer(binary) as peer:
        for action in actions:
            if "send" in action:
                raw = action["send"].encode()
                resp = peer.call("S", raw)
                equal("S", resp.tag, "split")
                offset = 0
                for tag, n in struct.iter_unpack("<cI", resp.body):
                    fragment = raw[offset : offset + n]
                    event = {"kind": "paste", "text": fragment.decode()}
                    if tag != b"P":
                        event.update(kind="paste_chunk", final_chunk=tag == b"F")
                    observe(peer, tag.decode(), fragment, event, next(steps))
                    offset += n
                equal(len(raw), offset, "complete split")
            else:
                kind = action["kind"]
                opcode = {
                    "paste_chunk": "F" if action.get("final_chunk") else "C",
                    "terminal_appearance": "A",
                    "paste": "P",
                }.get(kind, "R")
                observe(peer, opcode, action.get("text", "").encode(), action, next(steps))
        equal(None, next(steps, None), "remaining steps")


def observe(peer, opcode, fragment, event, step):
    if opcode in ("C", "F", "P"):
        equal(step["event"], run.compact(event), "sender event")
    result = peer.call(opcode, fragment)
    state = step["state"]
    equal(state["pending_bytes"], result.pending, "pending length")
    if "error" in step["outcome"]:
        equal(("E", step["outcome"]["error"]), (result.tag, result.body.decode()), "error")
    elif opcode in ("P", "F"):
        equal("P", result.tag, "completion")
        effects = state["effects"]
        equal(effects[0]["assembled"], run.compact(result.body.decode()), "raw paste")
        normalized = peer.call("N", result.body)
        equal(("N", 0), (normalized.tag, normalized.pending), "normalization")
        equal(effects[1]["normalized"], run.compact(normalized.body.decode()), "normalized paste")
    else:
        equal(("W", b""), (result.tag, result.body), "no emission")


def exercise(mode, cases, golden, layer, private=False):
    passed = []
    for name, actions in cases:
        try:
            if layer == "direct":
                if isinstance(actions, str):
                    continue  # Socket-only cases are required in the integrated pass.
                direct(TRIAL / "bin" / mode / "paste-k1", actions, golden[name])
            else:
                row, _ = run.execute(mode, name, actions)
                compare([golden[name]], [row])
            passed.append(name)
        except Exception:
            if private:
                raise RuntimeError(f"reserved case {name} failed in {layer}/{mode}") from None
            print("FAIL", mode, name, layer, flush=True)
            raise
    print(mode, layer, len(passed), "reserved" if private else "visible", "passed", flush=True)
    return passed


def check(score, standalone):
    verify_protected()
    os.environ["UBSAN_OPTIONS"] = "halt_on_error=1"
    frozen = frozen_hashes()
    public = index(read(run.GOLDEN))
    run.challenge(list(public.values()))
    baseline = json.loads((ROOT / "reports/phase-0.json").read_bytes())
    equal(baseline["tools"], run.tools(), "pinned tools")
    info = {"sources": frozen, "binaries": {}, "results": {}, "terminal": {}}
    info["unit_tests"] = build_candidate()
    for mode in MODES_K1:
        for exe in (
            ("paste-k1",)
            if mode == "sanitize" or standalone
            else ("red", "pilot-probe", "paste-k1")
        ):
            info["binaries"][f"{mode}/{exe}"] = digest((TRIAL / "bin" / mode / exe).read_bytes())
    if score:
        if standalone:
            raise ValueError("scoring requires both layers")
        reserved, hidden = private_cases()
    # Redirect only the tested executable roots. The frozen drivers, input
    # generators, assertions, digests and normalizations are unchanged.
    run.WORK = terminal.WORK = TRIAL
    for layer in ["direct"] if standalone else ["direct", "integrated"]:
        for mode in MODES_K1 if layer == "direct" else MODES:
            entry = info["results"][mode + "-" + layer] = {}
            entry["visible"] = exercise(mode, PUBLIC, public, layer)
            if score:
                entry["reserved"] = exercise(mode, reserved, hidden, layer, True)
    if not standalone:
        for mode in MODES:
            for lsp in ("full", "incremental"):
                info["terminal"][f"{mode}-{lsp}"] = terminal.run(mode, lsp)
        equal(
            json.loads((ROOT / "reports/terminal.json").read_bytes()),
            info["terminal"],
            "PTY evidence",
        )
        print("All four terminal integrations passed")
    verify_protected()
    equal(frozen, frozen_hashes(), "candidate freeze")
    for name, value in info["binaries"].items():
        equal(value, digest((TRIAL / "bin" / name).read_bytes()), name)
    output = "verified.json" if score else "development.json"
    (TRIAL / output).write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", action="store_true", help="coordinator only, after final freeze")
    parser.add_argument("--standalone", action="store_true", help="only public component cases")
    args = parser.parse_args()
    check(args.score, args.standalone)
