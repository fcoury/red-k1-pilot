"""Compare bytes, styles and document changes from clean native builds."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import ROOT, WORK
from cases import FILES, requests
from freeze import fixed, hidden, receipts, TRACE
from harness import (
    project,
    tool,
    digest,
    encode,
    compare,
    challenge,
    observe_sync,
    until,
    wait_quit,
)
from terminal import launch, environment, start, wait, send

MODES = ("debug", "release", "sanitize", "asan")


def native(mode):
    return WORK / mode / "red-k1"


def adapter(mode):
    return WORK / mode / "language"


def snapshot():
    paths = []
    for name in ("src", "migration/drivers/language", "phase8", "native"):
        for path in (ROOT / name).rglob("*"):
            if path.is_file() and not any(x.startswith(".") for x in path.relative_to(ROOT).parts):
                if path.suffix in (
                    ".k1",
                    ".c",
                    ".h",
                    ".toml",
                    ".lock",
                    ".rs",
                    ".json",
                    ".jsonl",
                    ".py",
                ):
                    paths.append(path)
    paths.extend(
        ROOT / name
        for name in ("scripts/build.sh", "phase7/check.py", "migration/phase65/validate.py")
    )
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in sorted(paths)}


def assemble():
    # Reuse the Phase 7 native builds and verify their inputs before staging.
    # The core and the independent comparison executable use the same files.
    sys.path.insert(0, str(ROOT / "migration"))
    from phase65 import validate

    validate.tools()
    prior = ROOT / ".work/phase7"
    info = json.loads((prior / "public.json").read_bytes())
    if any(digest((ROOT / p).read_bytes()) != sha for p, sha in info["sources"].items()):
        raise RuntimeError("rebuild the native app with phase7/check.py")
    builds = {}
    directory = ROOT / "migration/drivers/language"
    for mode in MODES:
        app = prior / mode / "red-k1"
        if digest(app.read_bytes()) != info["builds"][mode]["sha256"]:
            raise RuntimeError("unexpected native executable")
        folder = WORK / mode
        folder.mkdir(parents=True, exist_ok=True)
        staged = folder / "app.new"
        shutil.copy2(app, staged)
        staged.replace(native(mode))
        with tempfile.TemporaryDirectory(dir=folder) as d:
            root = Path(d)
            for path in [*validate.modules(), *directory.glob("*.k1")]:
                dst = root / path.relative_to(ROOT)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, dst)
            library = root / "src/text/libs/libredunicode.a"
            library.parent.mkdir()
            shutil.copy2(prior / "unicode/release/libredunicode.a", library)
            if digest(library.read_bytes()) != info["unicode"]:
                raise RuntimeError("unexpected Unicode archive")
            where = root / "migration/drivers/language"
            if mode == "asan":
                built = where / "checked"
                instrumentation = validate.instrument(where, library, built)
            else:
                subprocess.run(
                    ["k1", "build", ".", "--no-cache", *validate.FLAGS[mode]],
                    cwd=where,
                    check=True,
                    timeout=120,
                )
                built = where / ".k1-out/language"
            built.replace(adapter(mode))
        builds[mode] = {
            "editor": info["builds"][mode],
            "adapter": digest(adapter(mode).read_bytes()),
        }
    builds["asan"]["adapter_instrumentation"] = instrumentation
    return builds


def invoke(exe, cwd, action, arg, text):
    p = subprocess.run(
        [exe, action, arg],
        cwd=cwd,
        env=environment(cwd),
        input=text.encode(),
        capture_output=True,
        timeout=10,
    )
    if p.returncode or b"Sanitizer" in p.stderr or b"runtime error:" in p.stderr:
        raise RuntimeError(f"{action} failed: {p.returncode} {p.stderr[-170:]!r}")
    return p.stdout.decode().splitlines()


def syntax(exe, c, workspace):
    text = c["text"]
    style = [[0, 0] for _ in text.encode()]
    for line in invoke(exe, workspace, "syntax", c["file"], text):
        a, b, color, flags = map(int, line.split())
        if not 0 <= a < b <= len(style) or not 0 <= color <= 0xFFFFFF or not 0 <= flags <= 3:
            raise ValueError("unexpected style range")
        for i in range(a, b):
            style[i] = [color, flags]
    return style


def search(exe, c, workspace):
    result = {}
    for row in invoke(exe, workspace, "cancel" if c.get("cancel") else "search", c["text"], ""):
        path, y, a, b = row.split("\t")
        result.setdefault((path, int(y)), []).append([int(a), int(b)])
    return [[path, y, hits] for (path, y), hits in sorted(result.items())]


def command(run, cmd):
    send(run, ":" + cmd)
    wait(run, lambda r: r and ":" + cmd in r[-1])
    run("send-keys", "-t", "pilot", "Enter")


def opened(root):
    return until(root, lambda events: any(e["method"] == "textDocument/didOpen" for e in events))


def format_result(exe, c):
    lsp = c["op"] == "edits"
    with project({"sample.rs": c["text"]}) as (root, workspace):
        if lsp:
            (root / "options.json").write_bytes(
                encode(dict(sync=2, edits=c["edits"], fragment=True))
            )
            args = ["--lsp", str(tool(root, "server"))]
        else:
            args = ["--formatter", str(tool(root, "formatter"))]
        with launch(exe, workspace, args + ["sample.rs"]) as run:
            start(run)
            if lsp:
                opened(root)
            command(run, "format")
            frame = wait(run, lambda s: not s[-1].startswith(":") and "format" in s[-1].lower())
            notice = frame[-1].lower()
            error = "failed" in notice or "error" in notice
            if error and "[+]" in frame[-2]:
                raise ValueError("failed edit changed document")
            command(run, "wq")
            wait_quit(run)
        raw = (workspace / "sample.rs").read_bytes()
        if error:
            if raw != c["text"].encode():
                raise ValueError("failed format modified file")
            if lsp and "invalid edit" not in notice:
                raise ValueError(notice)
            return {"error": "invalid edit" if lsp else "formatter failed"}
        return {"text": raw.decode()}


def run_cases(mode, cases, files=FILES):
    result = {}
    with project(files) as (_, workspace):
        for c in cases:
            if c["op"] == "syntax":
                result[c["id"]] = syntax(adapter(mode), c, workspace)
            elif c["op"] == "search":
                result[c["id"]] = search(adapter(mode), c, workspace)
    work = [c for c in cases if c["op"] in ("edits", "format")]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for c, res in zip(
            work, pool.map(lambda c: format_result(native(mode), c), work), strict=True
        ):
            result[c["id"]] = res
    return [[c["id"], result[c["id"]]] for c in cases]


def verify_builds(info):
    if info["sources"] != snapshot():
        raise ValueError("source drift")
    for m, b in info["builds"].items():
        if (
            digest(native(m).read_bytes()) != b["editor"]["sha256"]
            or digest(adapter(m).read_bytes()) != b["adapter"]
        ):
            raise ValueError("executable drift")


def check(score):
    data = fixed()
    sources = snapshot()
    info = {"source": data["source"], "sources": sources, "builds": assemble()}
    verify_builds(info)
    expected = list(map(json.loads, TRACE.read_bytes().splitlines()))
    cases = list(requests())
    if (
        receipts(cases, expected[: len(cases)]) != data["public"]
        or challenge(expected) != data["challenges"]
    ):
        raise ValueError("public reference drift")
    info["public"] = {}
    for mode in MODES:
        result = run_cases(mode, cases)
        result.extend([[f"sync-{s}", observe_sync(native(mode), s)] for s in (1, 2)])
        compare(expected, result)
        info["public"][mode] = dict(passed=len(result), failed=0, skipped=0)
        print(mode, info["public"][mode], flush=True)
    if score:
        verify_builds(info)
        lock = WORK / ("scored-" + data["cohort"] + ".json")
        if lock.exists() and json.loads(lock.read_bytes()) != sources:
            raise ValueError("changed candidate requires a fresh cohort")
        if not lock.exists():
            lock.write_bytes(encode(sources))
        private = hidden(data)
        info["reserved"] = {}
        for mode in MODES:
            try:
                if receipts(private, run_cases(mode, private)) != data["reserved"]:
                    raise ValueError("private result drift")
            except Exception:
                raise RuntimeError("reserved comparison failed") from None
            info["reserved"][mode] = dict(passed=len(private), failed=0, skipped=0)
            print(mode, info["reserved"][mode], flush=True)
    verify_builds(info)
    if data != fixed():
        raise RuntimeError("changed checks")
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    check("--score" in sys.argv[1:])
