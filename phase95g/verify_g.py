"""Compare the two unchanged scripts with the pinned Rust fixture via native tmux input."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_g import (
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
    visible,
    install,
)

sys.path.insert(0, str(ROOT / "phase95f"))
from verify_f import (
    host,
    snapshot as previous_snapshot,
    require,
    launch,
    start,
    expect,
    invoke,
    command,
    end,
    send,
    wait,
    rows,
    keys,
    INSPECT,
    showing,
)
from verify_d import dismissed


def record(exe, worker, c):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        entry = install(root, c["owner"])
        for path, text in c["files"].items():
            (root / path).write_text(text)
        (root / "inspect.lua").write_text(INSPECT)
        args = [
            "--plugin-host",
            str(worker),
            "--plugin",
            "inspect.lua",
            "--grant-documents",
            "inspect/Inspect",
            "--grant-workspace",
            "buffer_picker/BufferPicker",
            *c["files"],
        ]
        with launch(exe, root, args) as run:
            start(run)
            wait(run, lambda s: "Loaded inspect" in s[-1])
            expect(run, "plugin-load " + entry, "Loaded " + c["owner"])
            command(run, "plugin " + c["command"])
            frames = []
            for frame, seq in [(c["initial"], c["keys"]), (c["filtered"], [c["final"]])]:
                wait(run, lambda lines: visible(c, frame, lines[:-2]))
                frames.append(frame)
                keys(run, seq)
            dismissed(run)
            revision, text = invoke(run, "Inspect").split("|", 1)
            state = rows(run)
            active = next((p for p in c["files"] if p in state[-2]), None)
            require(active and "[+]" not in state[-2], c["name"] + " changed the file")
            end(run)
        require(
            all((root / p).read_bytes() == s.encode() for p, s in c["files"].items()),
            "implicit write",
        )
        return dict(
            name=c["name"],
            frames=frames,
            active=active,
            text=json.loads(text),
            revision=int(revision),
            dialog=showing(state, c["title"]),
        )


def snapshot():
    return {
        **previous_snapshot(),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for folder in (HERE,)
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
                    raise RuntimeError("private plugin comparison failed") from None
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
