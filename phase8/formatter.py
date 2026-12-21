#!/usr/bin/env python3
"""Test-only local formatter. Never edits files."""

from pathlib import Path
import sys
import time

root = Path(__file__).parent
text = sys.stdin.buffer.read().decode()
(root / "formatter-started").write_text("yes")
if text.startswith("fail-format"):
    print("test failure", file=sys.stderr)
    raise SystemExit(3)
if text.startswith("wait-format"):
    until = time.monotonic() + 5
    while not (root / "release").exists() and time.monotonic() < until:
        time.sleep(0.01)
if text.startswith("bad-output"):
    sys.stdout.buffer.write(b"\xff")
else:
    sys.stdout.buffer.write(("\n".join(line.rstrip() for line in text.split("\n"))).encode())
