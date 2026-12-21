"""Instrument the K1-generated LLVM functions and verify emitted ASan hooks.

The pinned K1 --sanitize executable loads the runtime but has no load/store
hooks on this Mac. Keep that build and produce this additional diagnostic
binary from the same source. The separately compiled Rust library stays native.
"""

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import sys

from build import ROOT, WORK, sha

sys.path.insert(0, str(ROOT / "migration"))
from layers import layer_sources


def hooks(path):
    undefined = subprocess.check_output(["nm", "-u", path], text=True)
    return sorted(set(re.findall(r"__asan_report_(?:load|store)\w+", undefined)))


def instrument():
    directory = WORK / "asan"
    directory.mkdir(parents=True, exist_ok=True)
    library = WORK / "debug/libs/libredunicode.a"
    sdk = Path(os.environ.get("K1_HOME", "/opt/homebrew/share/k1/v2026.12.02"))
    target = directory / "text"
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        path = Path(tmp) / "text"
        (path / "libs").mkdir(parents=True)
        for f in layer_sources("text"):
            shutil.copy2(f, path)
        shutil.copy2(library, path / "libs")
        subprocess.run(
            ["k1", "build", ".", "--emit-llvm", "--no-cache"], cwd=path, check=True, timeout=120
        )
        original = (path / ".k1-out/text.ll").read_text()
        # Apple Clang 21 cannot parse the newer optional optimization attribute.
        # Drop only that attribute. Keep instructions and call signatures intact.
        ir = re.sub(r"(?m)^(attributes #\d+ = \{ [^\n]*?)nocreateundeforpoison ", r"\1", original)
        ir, count = re.subn(r"(?m)^(define [^\n]*\)) (#[0-9]+.*\{)$", r"\1 sanitize_address \2", ir)
        if not count or count != len(re.findall(r"(?m)^define ", original)):
            raise RuntimeError("unknown K1 IR format or incomplete instrumentation")
        (path / "checked.ll").write_text(ir)
        flags = ["clang", "-mmacosx-version-min=15.0", "-fsanitize=address"]
        subprocess.run([*flags, "-O1", "-c", "checked.ll", "-o", "checked.o"], cwd=path, check=True)
        subprocess.run(
            [*flags, "checked.o", library, sdk / "modules/core/libs/libk1rt.a", "-o", target],
            cwd=path,
            check=True,
        )
    observed = hooks(target)
    if not all(any(op in h for h in observed) for op in ("load", "store")):
        raise RuntimeError("no address checks present in executable")
    print("ASan", count, "functions marked,", len(observed), "load/store hook names", flush=True)
    return {
        "sha256": sha(target.read_bytes()),
        "bridge": sha(library.read_bytes()),
        "functions": count,
        "hooks": observed,
        "clang": subprocess.check_output(["clang", "--version"], text=True).splitlines()[0],
    }
