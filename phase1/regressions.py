"""Reviewer cases stay separate from the original visible and reserved matrix."""

import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchmark import compile_rust
from check import MODES_K1, TRIAL
from compare import equal
from transport import Peer
from cases import chunk, encode, sandbox


def faulty_peer(binary):
    # Use a real staged host with an intentionally broken peer in a fresh
    # directory. The executable under test and the real guest stay untouched.
    with tempfile.TemporaryDirectory(dir=TRIAL) as d:
        root = Path(d)
        env = sandbox(root)
        host = root / "pilot-probe"
        shutil.copy2(binary, host)
        peer = root / "paste-k1"
        peer.write_text("#!" + sys.executable + "\n" + r"""
import struct, sys
responses = {b'C':(b'P',b'x'), b'F':(b'W',b''), b'S':(b'S', struct.pack('<cI',b'C',1))}
while head := sys.stdin.buffer.read(5):
    op, size = struct.unpack('<cI',head)
    sys.stdin.buffer.read(size)
    tag, body = responses.get(op,(b'W',b''))
    sys.stdout.buffer.write(struct.pack('<cIII',tag,0,0,len(body))+body)
    sys.stdout.buffer.flush()
""")
        peer.chmod(0o700)
        for action in [chunk("x"), chunk("x", True), {"send": "x"}]:
            result = subprocess.run(
                [host], input=encode([action]), cwd=root, env=env, capture_output=True, timeout=15
            )
            if "send" in action:
                if result.returncode != 1 or b"invalid K1 split sequence" not in result.stderr:
                    raise AssertionError(
                        f"missing final flag accepted or wrong error: {result.stderr!r}"
                    )
            else:
                result.check_returncode()
                outcome = json.loads(result.stdout)["steps"][0]["outcome"]
                if "invalid assembler reply" not in outcome.get("error", ""):
                    raise AssertionError(f"wrong completion for {action}")
    print(f"{binary.parent.name}: three invalid guest replies rejected", flush=True)


def check(binary):
    no_load = subprocess.run(
        [binary], input=struct.pack("<cI", b"B", 0), capture_output=True, timeout=10
    )
    equal(b"", no_load.stdout, "B before L has no reply")
    if no_load.returncode == 0:
        raise AssertionError("B before L must fail")
    for payload, suffix in [(b"", b""), (b"y", b"z"), (b"a" * 131073, b"z")]:
        with Peer(binary) as peer:
            equal(1, peer.call("C", b"x").pending, "unfinished fragment")
            equal(1, peer.call("L", payload).pending, "preload preserves prefix")
            sample = peer.call("B")
            equal(
                ("B", 1, payload),
                (sample.tag, sample.pending, sample.body[8:]),
                "isolated measurement",
            )
            after = peer.call("F", suffix)
            equal(("P", 0, b"x" + suffix), (after.tag, after.pending, after.body), "later paste")
    print(f"{binary.parent.name}/{binary.name}: four benchmark isolation checks passed", flush=True)


if __name__ == "__main__":
    check(compile_rust())
    for mode in MODES_K1:
        check(TRIAL / "bin" / mode / "paste-k1")
        if mode != "sanitize":
            faulty_peer(TRIAL / "bin" / mode / "pilot-probe")
