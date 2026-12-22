"""Compare actual K1 terminal commands against the independent Rust CLI fixture."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference import (
    HERE,
    ROOT,
    WORK,
    TRACE,
    public,
    hidden,
    challenge,
    fixed,
    receipts,
    encode,
    digest,
    compare,
)
from verify import (
    host,
    snapshot as prior_snapshot,
    require,
    launch,
    start,
    command,
    invoke,
    end,
    send,
    wait,
    rows,
)

INSPECT = """local red=require("red")
red.command{name="Identity",run=function(ctx)
    local doc=ctx.documents.snapshot().document
    ctx.ui.message(doc.buffer_index.." "..doc.revision.." "..doc.path:match("[^/]+$"))
end}
"""


def flags(worker, *grants):
    args = ["--plugin-host", str(worker)]
    for grant in grants:
        args += ["--grant-workspace", grant]
    return args


def expect(run, text, value):
    got = invoke(run, text)
    require(got == value, f"{text}: expected {value!r}, found {got!r}")


def record(exe, worker, c):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        paths = list(c["files"])
        for name, text in c["files"].items():
            path = root / name
            require(path.resolve().is_relative_to(root), "nonlocal fixture")
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(text.encode())
        (root / "state.lua").write_text(c["source"])
        (root / "probe.lua").write_text(INSPECT)
        args = flags(worker, "state/Show") + ["--grant-documents", "probe/Identity", *paths]
        with launch(exe, root, args, "wrap = true") as run:
            start(run)
            for plugin in ["state", "probe"]:
                expect(run, f"plugin-load {plugin}.lua", "Loaded " + plugin)
            value = invoke(run, "plugin Show")
            status = rows(run)[-2]
            identity = invoke(run, "plugin Identity")
            index, rev, leaf = identity.split(" ", 2)
            active = paths[int(index)]
            require(
                Path(active).name == leaf and leaf in status, f"{identity} missing from {status}"
            )
            for path, text in c["files"].items():
                require((root / path).read_bytes() == text.encode(), "implicit write")
            expect(run, "w", "Written")
            end(run)
        raw = (root / active).read_bytes()
        require(("[+]" in status) == (raw != c["files"][active].encode()), "dirty flag mismatch")
        for path, text in c["files"].items():
            if path != active:
                require((root / path).read_bytes() == text.encode(), "wrong file saved")
        return dict(
            name=c["name"], active=active, text=raw.decode(), revision=int(rev), result=value
        )


def snapshot():
    return {
        **prior_snapshot(),
        "examples/plugins/workspace.lua": digest(
            (ROOT / "examples/plugins/workspace.lua").read_bytes()
        ),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for p in sorted(HERE.iterdir())
            if p.suffix in (".py", ".md", ".json", ".jsonl", ".lua")
        },
    }


def verify(info):
    require(info["snapshot"] == snapshot(), "source changed")
    host.verify_builds(info["host"])


def run(score):
    data = fixed()
    previous = json.loads((host.WORK / "public.json").read_bytes())
    info = dict(snapshot=snapshot(), host=previous)
    verify(info)
    cases = list(public())
    expected = list(map(json.loads, TRACE.read_bytes().splitlines()))
    require(
        receipts(cases, expected) == data["public"] and challenge(expected) == data["faults"],
        "reference drift",
    )
    for label in (["public", "reserved"] if score else ["public"]):
        if label == "reserved":
            verify(info)
            lock = WORK / ("scored-" + data["cohort"] + ".json")
            if lock.exists():
                require(json.loads(lock.read_bytes()) == info["snapshot"], "require new cohort")
            else:
                lock.write_bytes(encode(info["snapshot"]))
            cases = hidden(data)
        info[label] = {}
        for mode in host.MODES:
            try:
                with ThreadPoolExecutor(max_workers=3) as pool:
                    out = list(
                        pool.map(lambda c: record(host.program(mode), host.worker(mode), c), cases)
                    )
                if label == "public":
                    compare(expected, out)
                require(receipts(cases, out) == data[label], "mismatch")
            except Exception:
                if label == "reserved":
                    raise RuntimeError("reserved comparison failed") from None
                raise
            info[label][mode] = dict(passed=len(out), failed=0, skipped=0)
            print(label, mode, info[label][mode], flush=True)
    verify(info)
    require(fixed() == data, "changed inputs")
    (WORK / ("verified.json" if score else "public.json")).write_text(
        json.dumps(info, indent=2) + "\n"
    )


if __name__ == "__main__":
    run("--score" in sys.argv[1:])
