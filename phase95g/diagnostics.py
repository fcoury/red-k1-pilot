"""Inspect the failure hidden by 'Plugin load failed' without leaking it at runtime."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_g import WORK, ROOT, HERE, fixed, digest
from cases_g import ENTRIES, install


def inputs():
    return {
        str(p.relative_to(ROOT)): digest(p.read_bytes())
        for p in sorted((ROOT / "native/plugins/src").iterdir())
        if p.suffix in (".rs", ".lua")
    }


def diagnose():
    fixed()
    before = inputs()
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        for name in ENTRIES:
            install(root, name)
        worker = root / "worker"
        shutil.copytree(ROOT / "native/plugins", worker, ignore=shutil.ignore_patterns("target"))
        manifest = worker / "Cargo.toml"
        manifest.write_text(
            manifest.read_text().replace("../../reference/", str(ROOT / "reference") + "/")
        )
        source = worker / "src/lua.rs"
        text = source.read_text()
        assert text.count('"unknown event"') == 1
        source.write_text(text.replace('"unknown event"', '"unknown event {event}"'))
        with (worker / "src/main.rs").open("a") as f:
            f.write("\n" + (HERE / "diagnostics.rs").read_text())
        env = dict(
            os.environ,
            CARGO_TARGET_DIR=str(WORK / "diagnostic-target"),
            RUSTC_WRAPPER="",
            RED_BUNDLE_FIXTURE=d,
        )
        subprocess.run(
            ["cargo", "test", "--offline", "--locked", "bundled_load_diagnostics"],
            cwd=worker,
            env=env,
            check=True,
        )
        observations = json.loads((root / "observed.json").read_bytes())
        if before != inputs() or observations.keys() != ENTRIES.keys():
            raise ValueError("diagnostic drift")
        (WORK / "diagnostics.json").write_text(
            json.dumps(dict(sources=before, results=observations), indent=2) + "\n"
        )
        print(observations)


if __name__ == "__main__":
    diagnose()
