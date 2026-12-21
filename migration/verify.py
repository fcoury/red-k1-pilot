"""Run the staged reference suites in order, keeping the comparison programs isolated."""

import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def steps(score):
    flag = ("--score",) if score else ()
    yield ("scripts/test_complete_phase.py",)
    yield ("migration/phase65/boundaries.py",)
    yield ("migration/phase65/check_categories.py",)
    yield ("verification/run.py",)
    for phase in range(1, 7):
        if phase == 2:
            yield ("phase2/reference_tests.py",)
        yield (f"phase{phase}/check.py", *flag)
        if phase < 4:
            yield (f"phase{phase}/regressions.py",)
        if phase in (3, 4):
            yield (f"phase{phase}/lifetime.py",)
    yield ("phase3/journey.py",)
    yield ("phase4/show.py", "--paste")
    yield ("tests/preview.py",)
    if score:
        yield ("phase5/terminal.py",)
        yield ("phase6/terminal.py",)
        yield ("phase1/benchmark.py",)
        for phase in range(2, 7):
            yield (f"phase{phase}/measure.py",)
        yield ("benchmarks/history_marks.py",)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--score",
        action="store_true",
        help="coordinator only, run historical and fresh reserved cases and measure the reviewed build",
    )
    os.environ.pop("NO_COLOR", None)
    for step in steps(parser.parse_args().score):
        print("Running", " ".join(step), flush=True)
        subprocess.run([sys.executable, "-B", *step], cwd=ROOT, check=True)
