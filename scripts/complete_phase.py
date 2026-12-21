"""Preserve a completed phase on its own local branch without moving older snapshots."""

import argparse
import os
from pathlib import Path
import subprocess

os.environ.pop("NO_COLOR", None)
ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", "-C", ROOT, *args], text=True).strip()


def complete(number):
    # This is a named milestone between 6 and 7. Keep earlier integer
    # snapshots immutable and require 6.5 to be in the history of Phase 7.
    n = str(number)
    if n != "6.5" and not (n.isascii() and n.isdecimal() and str(int(n)) == n):
        raise SystemExit("Choose a nonnegative phase number or 6.5.")
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise SystemExit("Choose a clean main checkout.")
    head = git("rev-parse", "refs/heads/main")
    name = f"phase-{n}"
    ref = f"refs/heads/{name}"
    report = f"reports/{name}/README.md" if n != "0" else "reports/phase-0.md"
    if not git("ls-tree", "--name-only", head, "--", report):
        raise SystemExit(f"Missing committed report at {report}")
    previous = range(7 if n == "6.5" else int(n))
    for phase in previous:
        git("merge-base", "--is-ancestor", f"refs/heads/phase-{phase}", head)
    if len(previous) >= 7 and n != "6.5":
        git("merge-base", "--is-ancestor", "refs/heads/phase-6.5", head)
    if git("branch", "--list", name):
        if git("rev-parse", ref) != head:
            raise SystemExit(f"Preserving existing {name}. It points at a different snapshot.")
    else:
        git("branch", "--no-track", name, head)
    if git("rev-parse", ref) != git("rev-parse", "refs/heads/main"):
        raise SystemExit("Branch changed during snapshot. Check main and the phase branch.")
    print(f"{name} and main both point at {head}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase")
    complete(parser.parse_args().phase)
