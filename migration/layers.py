"""Assemble the original isolated Phase 1–4 test modules from their new owners."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src"
DRIVERS = ROOT / "migration/drivers"


def layer_sources(module):
    # The executable manifest belongs to the test driver. Its companion
    # library manifest only participates in the application build.
    sources = [p for p in (SOURCE / module).glob("*.k1") if p.name != "build.k1"]
    paths = sorted([*sources, *(DRIVERS / module).glob("*.k1")])
    if not sources or len({path.name for path in paths}) != len(paths):
        raise RuntimeError(f"missing or duplicate sources for {module}")
    return paths
