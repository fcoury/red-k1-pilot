"""Share the app build and verify the original oracle inputs in their historical namespaces."""

import hashlib
import json
import os
from pathlib import Path
from functools import cache
import re
import shutil
import subprocess
import sys
import tempfile

from layers import DRIVERS, ROOT, SOURCE, layer_sources
from .trials import corrections, reserved
from .review import cases as review_cases

HERE = Path(__file__).resolve().parent
SDK = Path(os.environ.get("K1_HOME", "/opt/homebrew/share/k1/v2026.12.02"))
FLAGS = {"debug": ["--debug"], "release": ["--optimize"], "sanitize": ["--debug", "--sanitize"]}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs_for(phase):
    return json.loads((HERE / f"phase{phase}.json").read_bytes())


def with_document_history(pinned):
    """Version the candidate transaction source, retaining the original comparisons."""
    key = "candidate/history/edits.k1"
    version = json.loads((ROOT / "phase95/history.json").read_bytes())
    if pinned[key] != version["phase-4"]:
        raise RuntimeError("unexpected historical transaction source")
    ordered = json.loads((ROOT / "phase95b/history.json").read_bytes())
    if ordered["phase-9.5-a"] != version["phase-9.5-a"]:
        raise RuntimeError("unexpected parent for workspace history ordering")
    preview = json.loads((ROOT / "phase95g33/history.json").read_bytes())
    if preview["phase-9.5-b"] != ordered["phase-9.5-b"]:
        raise RuntimeError("unexpected parent for edit history previews")
    return {**pinned, key: preview["phase-9.5-g-33"]}


def fixed(phase, original):
    """Keep the original comparators and observations. Version the code under test."""
    original.verify()
    base = json.loads(original.BASELINE.read_bytes())
    current = inputs_for(phase)
    if base["source"] != current["source"] or digest(original.TRACE) != base["trace"]:
        raise RuntimeError("reference checkout or observations changed")
    for name, expected in current["protected"].items():
        if digest(ROOT / name) != expected:
            raise RuntimeError(f"changed Phase 6.5 input {name}")

    # Recreate the exact historical manifests of the lower-level modules
    # from the production sources plus the standalone test adapters.
    lower = {
        f"candidate/{name}/{file.name}": digest(file)
        for name in ("history", "storage", "text")
        for file in layer_sources(name)
    }
    lower["phase2/unicode.rs"] = digest(ROOT / "phase2/unicode.rs")
    if phase == 5:
        if (
            lower != with_document_history(base["dependencies"])
            or original.protected() != base["protected"]
        ):
            raise RuntimeError("Phase 5 protected inputs changed")
    else:
        # Phase 6 tested the old keyboard as a dependency. It is now part
        # of the candidate and is tested in its own right by Phase 5.
        archived = json.loads((ROOT / "reports/phase-5/verified.json").read_bytes())["sources"]
        old_keys = {
            key: value
            for key, value in archived.items()
            if key.startswith("candidate/keyboard/") and key.endswith(".k1")
        }
        expected = {**original.protected(), **lower, **old_keys}
        if expected != with_document_history(base["protected"]):
            raise RuntimeError("Phase 6 protected inputs changed")
    review = json.loads((HERE / "review.json").read_bytes())
    if digest(HERE / "review.py") != review["generator_sha256"]:
        raise ValueError("Phase 6.5 review cases changed")
    return {
        **base,
        "corrections": current["corrections"],
        "fresh": current["fresh"],
        "architecture": review[f"phase{phase}"],
    }


def review_digest(records):
    return hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()


def fresh(phase, original, variations):
    private = original.STORE / inputs_for(phase)["cohort"]
    seed = int.from_bytes((private / "seed").read_bytes(), "little")
    return list(reserved(phase, seed, variations))


def modules():
    yield from (SOURCE / "platform").glob("*.c")
    for directory in (SOURCE, DRIVERS / "keyboard", DRIVERS / "screen", DRIVERS / "wire"):
        for file in directory.rglob("*.k1"):
            if not any(part.startswith(".") for part in file.relative_to(ROOT).parts):
                yield file


def snapshot():
    paths = [
        *modules(),
        *HERE.glob("*.py"),
        *HERE.glob("*.json"),
        *HERE.glob("*.rs"),
        HERE / "contract.md",
        HERE.parent / "layers.py",
        ROOT / "phase95/history.json",
        ROOT / "phase95b/history.json",
        ROOT / "phase95g33/history.json",
        ROOT / "native/unicode.rs",
        ROOT / "native/search.rs",
        ROOT / "native/Cargo.toml",
        ROOT / "native/Cargo.lock",
        ROOT / "phase2/unicode.rs",
        ROOT / "tests/preview.py",
    ]
    for phase in ("phase5", "phase6"):
        folder = ROOT / phase
        paths.extend(folder.glob("*.py"))
        paths.extend(folder.glob("*.rs"))
        paths.extend(folder.glob("*.json"))
        paths.append(folder / "contract.md")
    return {str(p.relative_to(ROOT)): digest(p) for p in sorted(paths)}


def instrument(module, library, target, *, host=None):
    # The pinned compiler links ASan but doesn't instrument loads and stores.
    subprocess.run(
        ["k1", "build", ".", "--emit-llvm", "--no-cache"],
        cwd=module,
        check=True,
        timeout=120,
    )
    llvm = (module / f".k1-out/{module.name}.ll").read_text()
    ir = re.sub(r"(?m)^(attributes #\d+ = \{ [^\n]*?)nocreateundeforpoison ", r"\1", llvm)
    # LLVM 23 removed the size operand on whole-allocation lifetime markers.
    # Apple Clang 21 takes the legacy unknown-size sentinel on both markers.
    # Retain the marker and the original pointer, including its attributes.
    ir = re.sub(
        r"(?m)^(declare void @llvm\.lifetime\.(?:start|end)\.p0\()(ptr\b)",
        r"\1i64 immarg, \2",
        ir,
    )
    ir = re.sub(
        r"(?m)^([ \t]*(?:tail )?call void @llvm\.lifetime\.(?:start|end)\.p0\()(ptr\b)",
        r"\1i64 -1, \2",
        ir,
    )
    # The JSON decoder brings in f64 comparisons. K1 emits LLVM 23's
    # infinity literals, while the Apple assembler needs their IEEE bits.
    ir = re.sub(
        r"(?m)^([ \t]*%[^=\n]+ = fcmp \w+ double [^,\n]+, )([+-])inf\b",
        lambda m: m[1] + ("0x7FF0000000000000" if m[2] == "+" else "0xFFF0000000000000"),
        ir,
    )
    ir, count = re.subn(r"(?m)^(define [^\n]*\)) (#[0-9]+.*\{)$", r"\1 sanitize_address \2", ir)
    if not count or count != len(re.findall(r"(?m)^define ", llvm)):
        raise ValueError("unrecognized IR shape")
    (module / "checked.ll").write_text(ir)
    flags = ["clang", "-mmacosx-version-min=15.0", "-fsanitize=address"]
    subprocess.run([*flags, "-O1", "-c", "checked.ll", "-o", "checked.o"], cwd=module, check=True)
    subprocess.run(
        [
            *flags,
            "checked.o",
            library,
            host or library.parents[2] / "libs/libredhost.a",
            SDK / "modules/core/libs/libk1rt.a",
            "-o",
            target,
        ],
        cwd=module,
        check=True,
    )
    symbols = subprocess.check_output(["nm", "-u", target], text=True)
    hooks = sorted(set(re.findall(r"__asan_report_(?:load|store)\w+", symbols)))
    if not all(any(kind in h for h in hooks) for kind in ("load", "store")):
        raise RuntimeError("missing ASan checks")
    return {"functions": count, "hooks": hooks}


@cache
def app_unicode(profile):
    """Link the same Unicode entry points as the current native editor."""
    target = ROOT / ".work/phase7/unicode"
    cmd = ["cargo", "build", "--locked", "--manifest-path", ROOT / "native/Cargo.toml"]
    if profile == "release":
        cmd.append("--release")
    subprocess.run(cmd, cwd=ROOT, env=dict(os.environ, CARGO_TARGET_DIR=str(target)), check=True)
    return target / profile / "libredunicode.a"


def build(target, mode):
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        root = Path(tmp)
        for file in modules():
            path = root / file.relative_to(ROOT)
            path.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(file, path)
        module = root / "migration/drivers" / target.name
        library = root / "src/text/libs/libredunicode.a"
        library.parent.mkdir()
        profile = "release" if mode == "release" else "debug"
        shutil.copy2(app_unicode(profile), library)
        if mode == "asan":
            built = module / "checked"
            info = instrument(module, library, built)
        else:
            log = target.parent / "k1.log"
            with log.open("w") as stream:
                for action, directory in (
                    ("test", root / "src"),
                    ("test", module),
                    ("build", module),
                ):
                    result = subprocess.run(
                        ["k1", action, ".", *FLAGS[mode], "--no-cache"],
                        cwd=directory,
                        stdout=stream,
                        stderr=subprocess.STDOUT,
                        timeout=120,
                    )
                    if result.returncode:
                        raise RuntimeError(log.read_text()[-1600:])
            output = log.read_text()
            totals = re.findall(
                r"(src|keyboard|screen) (static )?test results: (\d+) passed, (\d+) failed(?:, (\d+) skipped)?",
                output,
            )
            if (
                len(totals) != 4
                or any(int(n) == 0 or int(e) or int(s or 0) for _, _, n, e, s in totals)
                or "Sanitizer" in output
                or "runtime error:" in output
            ):
                raise RuntimeError(output[-1600:])
            info = {
                name + ("_static" if tag else "_native"): int(n) for name, tag, n, _, _ in totals
            }
            if len(info) != 4:
                raise RuntimeError("missing core or adapter test results")
            built = module / ".k1-out" / target.name
        info["unicode"] = digest(library)
        built.replace(target)
    print(target.name, mode, info, flush=True)
    return {**info, "sha256": digest(target)}


def tools():
    os.environ.pop("NO_COLOR", None)
    os.environ["UBSAN_OPTIONS"] = "halt_on_error=1"
    os.environ["K1_HOME"] = str(SDK)
    os.environ["PATH"] = str(SDK / "bin") + os.pathsep + os.environ["PATH"]
    baseline = json.loads((ROOT / "reports/phase-0.json").read_bytes())["tools"]
    current = {
        "k1_sha256": digest(SDK / "bin/k1"),
        "rust": subprocess.check_output(["rustc", "-Vv"], text=True).strip(),
        "sdk": subprocess.check_output(["xcrun", "--show-sdk-version"], text=True).strip(),
        "python": sys.version.split()[0],
    }
    if any(baseline[k] != v for k, v in current.items()):
        raise RuntimeError("toolchain changed")
    return current


def verify(phase, work, original, program, public, review, variations, group, invalid, score):
    from build import PROFILES

    receipt = fixed(phase, original)
    start = snapshot()
    sdk = tools()
    info = {
        "phase": "6.5",
        "sources": start,
        "tools": sdk,
        "reference": receipt["source"],
        "oracles": {m: digest(original.oracle(m)) for m in PROFILES},
        "builds": {m: build(program(m), m) for m in [*FLAGS, "asan"]},
    }
    group("visible", list(public()), receipt, info)
    if phase == 5:
        review_receipt = {"review": json.loads((ROOT / "phase5/review.json").read_bytes())}
    else:
        review_receipt = receipt
    group("review", list(review()), review_receipt, info)
    group("corrections", list(corrections(phase)), receipt, info)
    group("architecture", list(review_cases(phase)), receipt, info)
    info["malformed"] = {m: invalid(program(m), False) for m in info["builds"]}
    for mode in PROFILES:
        info["malformed"]["rust-" + mode] = invalid(original.oracle(mode), True)
    print("Rejected", len(info["malformed"]["release"]), "malformed streams per build", flush=True)
    if score:
        if snapshot() != start or fixed(phase, original) != receipt:
            raise RuntimeError("source drift before scoring")
        group("reserved", original.hidden(receipt), receipt, info)
        # Claim this new cohort before exposing even a failure.
        lock = ROOT / ".work/phase65" / ("scored-" + inputs_for(phase)["cohort"] + ".json")
        lock.parent.mkdir(exist_ok=True, parents=True)
        if lock.exists():
            if json.loads(lock.read_bytes()) != start:
                raise RuntimeError("a changed candidate needs a fresh reserved cohort")
        else:
            with lock.open("x") as fp:
                json.dump(start, fp)
        group("fresh", fresh(phase, original, variations), receipt, info)
    if snapshot() != start or fixed(phase, original) != receipt:
        raise ValueError("source drift")
    if {m: digest(original.oracle(m)) for m in PROFILES} != info["oracles"]:
        raise ValueError("reference binary drift")
    for mode, entry in info["builds"].items():
        if digest(program(mode)) != entry["sha256"]:
            raise ValueError("binary drift")
    (work / ("verified-65.json" if score else "public-65.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )
