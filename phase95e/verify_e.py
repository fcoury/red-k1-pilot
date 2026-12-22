"""Exercise real editor commands against the same service scripts as the Red CLI."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_e import (
    HERE,
    ROOT,
    WORK,
    TRACE,
    public,
    hidden,
    challenge,
    receipts,
    encode,
    digest,
    compare,
    FILES,
)
from recheck_e import fixed

sys.path.insert(0, str(ROOT / "phase95d"))
from verify_d import (
    host,
    keys,
    snapshot as previous_snapshot,
    require,
    launch,
    start,
    command,
    end,
    send,
    wait,
    rows,
)

SEARCHING = "Searching... (Esc to cancel)"


def invoke(run, cmd):
    command(run, cmd)

    def finished(lines):
        text = lines[-1].strip()
        return (
            text
            and not text.startswith(":")
            and text not in ("Working...", "Loading...", "Running...", SEARCHING)
        )

    return wait(run, finished)[-1].strip()


def expect(run, cmd, expected):
    result = invoke(run, cmd)
    require(result == expected, f"{cmd}: expected {expected!r}, received {result!r}")


INSPECT = """local red=require("red")
red.command{name="Inspect",run=function(ctx)
    local doc=ctx.documents.snapshot().document
    ctx.ui.message(doc.revision.."|"..red.json.encode(doc.text))
end}
"""


def tool(root, body, name="provider"):
    path = root / name
    path.write_text(f"#!{sys.executable} -ISB\n" + body)
    path.chmod(0o700)
    return path


def provision(root, spec):
    data = "\n".join(spec["lines"]) + ("\n" if spec["newline"] and spec["lines"] else "")
    fd = 1 if spec["channel"] == "stdout" else 2
    exe = tool(
        root,
        f"""import os,sys
if sys.argv[1:]!={spec["args"]!r}: sys.exit(62)
os.write({fd},{data.encode()!r})
sys.exit({spec["code"]})
""",
    )
    args = ["--grant-process", f"service/localtool={exe}"]
    for value in spec["args"]:
        args += ["--process-arg", value]
    return args


def reported(run, cmd="Report", seconds=6):
    import time

    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        text = invoke(run, cmd)
        if text != "pending":
            return text
        time.sleep(0.018)
    raise RuntimeError("service did not finish")


def record(exe, worker, c):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        project = root / "project"
        project.mkdir()
        inputs = {**FILES, **c.get("files", {})}
        for path, text in inputs.items():
            target = project / path
            require(target.resolve().is_relative_to(project), "outside fixture")
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(text.encode())
        (root / "service.lua").write_text(c["source"])
        (root / "inspect.lua").write_text(INSPECT)
        args = [
            "--plugin-host",
            str(worker),
            "--root",
            "project",
            "--plugin",
            "inspect.lua",
            "--grant-documents",
            "inspect/Inspect",
        ]
        if "tool" in c:
            args += provision(root, c["tool"])
        if "files" in c:
            args += ["--grant-files", "service/Run"]
        with launch(exe, root, [*args, "project/doc.md"]) as run:
            start(run)
            wait(run, lambda s: "Loaded inspect" in s[-1])
            expect(run, "plugin-load service.lua", "Loaded service")
            expect(run, "Run", "armed")
            answer = reported(run)
            revision, text = invoke(run, "Inspect").split("|", 1)
            status = rows(run)[-2]
            require("doc.md" in status and "[+]" not in status, "file or dirty state changed")
            end(run)
        actual = {
            str(p.relative_to(project)): p.read_bytes() for p in project.rglob("*") if p.is_file()
        }
        require(actual == {k: v.encode() for k, v in inputs.items()}, "unexpected writes")
        return dict(
            name=c["name"],
            active="doc.md",
            text=json.loads(text),
            revision=int(revision),
            result=answer,
        )


def snapshot():
    return {
        **previous_snapshot(),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for folder in (HERE, ROOT / "examples/services")
            for p in sorted(folder.rglob("*"))
            if p.is_file() and not any(part.startswith(".") for part in p.relative_to(ROOT).parts)
        },
    }


def verify(info):
    require(info["snapshot"] == snapshot(), "source drift")
    host.verify_builds(info["host"])


def check(score):
    data = fixed()
    previous = json.loads((host.WORK / "public.json").read_bytes())
    info = dict(snapshot=snapshot(), host=previous)
    verify(info)
    expected = list(map(json.loads, TRACE.read_bytes().splitlines()))
    cases = list(public())
    require(
        receipts(cases, expected) == data["public"] and challenge(expected) == data["faults"],
        "reference drift",
    )
    for label in (["public", "reserved"] if score else ["public"]):
        if label == "reserved":
            verify(info)
            lock = WORK / ("scored-" + data["cohort"] + ".json")
            if lock.exists():
                require(json.loads(lock.read_bytes()) == info["snapshot"], "new cohort required")
            else:
                lock.write_bytes(encode(info["snapshot"]))
            cases = hidden(data)
        info[label] = {}
        for mode in host.MODES:
            try:
                with ThreadPoolExecutor(max_workers=3) as pool:
                    results = list(
                        pool.map(lambda c: record(host.program(mode), host.worker(mode), c), cases)
                    )
                if label == "public":
                    compare(expected, results)
                require(data[label] == receipts(cases, results), "commitment mismatch")
            except Exception:
                if label == "reserved":
                    raise RuntimeError("private service comparison failed") from None
                raise
            info[label][mode] = dict(passed=len(results), failed=0, skipped=0)
            print(label, mode, info[label][mode], flush=True)
    verify(info)
    require(data == fixed(), "changed reference")
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    check("--score" in sys.argv[1:])
