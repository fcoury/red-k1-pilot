"""Preserve a completed phase on its own local branch without moving older snapshots."""

import argparse
import os
from pathlib import Path
import subprocess

os.environ.pop("NO_COLOR", None)
ROOT = Path(__file__).resolve().parents[1]
INTERMEDIATE = (6, 9, 10)


def git(*args):
    return subprocess.check_output(["git", "-C", ROOT, *args], text=True).strip()


def complete(number):
    n = str(number)
    half = n in {f"{i}.5" for i in INTERMEDIATE}
    if not half and not (n.isascii() and n.isdecimal() and str(int(n)) == n):
        raise SystemExit("Choose a nonnegative integer phase or 6.5, 9.5 or 10.5.")
    if git("branch", "--show-current") != "main" or git("status", "--porcelain"):
        raise SystemExit("Choose a clean main checkout.")
    head = git("rev-parse", "refs/heads/main")
    name = f"phase-{n}"
    ref = f"refs/heads/{name}"
    report = f"reports/{name}/README.md" if n != "0" else "reports/phase-0.md"
    if not git("ls-tree", "--name-only", head, "--", report):
        raise SystemExit(f"Missing committed report at {report}")
    whole = int(n.split(".")[0])
    for phase in range(whole + int(half)):
        git("merge-base", "--is-ancestor", f"refs/heads/phase-{phase}", head)
    for milestone in INTERMEDIATE:
        if milestone < whole:
            git("merge-base", "--is-ancestor", f"refs/heads/phase-{milestone}.5", head)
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
