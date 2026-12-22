"""Exercise real editor commands against the same dialogs as the Red CLI."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import sys
import tempfile
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_d import (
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
    FILES,
)

sys.path.insert(0, str(ROOT / "phase95c"))
from verify_c import (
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
)

INSPECT = """local red=require("red")
red.command{name="Inspect",run=function(ctx)
    local doc=ctx.documents.snapshot().document
    ctx.ui.message(doc.revision.."|"..red.json.encode(doc.text))
end}
"""


def keys(run, seq):
    names = {
        "Escape": "Escape",
        "Enter": "Enter",
        "Up": "Up",
        "Down": "Down",
        "Left": "Left",
        "Right": "Right",
        "Backspace": "BSpace",
        "Tab": "Tab",
        "C-c": "C-c",
        "C-p": "C-p",
        "C-n": "C-n",
    }
    for k in seq:
        if k in names:
            run("send-keys", "-t", "pilot", names[k])
        else:
            run("send-keys", "-t", "pilot", "-l", "--", k)


def showing(lines, title):
    return any("┌" in line and title in line for line in lines[:-2])


def dismissed(run):
    return wait(
        run,
        lambda s: not any("┌" in line for line in s[:-2])
        and s[-1].strip() not in ("Running...", "Loading..."),
    )


@contextmanager
def workspace_for(c):
    if c["command"] != "JumpBuffer":
        with tempfile.TemporaryDirectory(dir=WORK) as folder:
            yield Path(folder)
        return
    # JumpBuffer displays absolute paths. The retype journey uses "z" to
    # reach the empty result set before Backspace. Neither the checkout
    # name nor a random temporary basename may add it to the candidates.
    root = Path("/private/tmp") / ("red-k1-" + uuid.uuid4().hex)
    root.mkdir(mode=0o700)
    try:
        yield root
    finally:
        shutil.rmtree(root)


def record(exe, worker, c):
    with workspace_for(c) as root:
        for path, text in FILES.items():
            (root / path).write_text(text)
        (root / "ui.lua").write_text(c["source"])
        (root / "inspect.lua").write_text(INSPECT)
        args = [
            "--plugin-host",
            str(worker),
            "--plugin",
            "inspect.lua",
            "--grant-documents",
            "inspect/Inspect",
            "--grant-workspace",
            "ui/JumpBuffer",
            *FILES,
        ]
        with launch(exe, root, args) as run:
            start(run)
            wait(run, lambda s: "Loaded inspect" in s[-1])
            expect(run, "plugin-load ui.lua", "Loaded ui")
            command(run, "plugin " + c["command"])
            frames = []
            for screen in c["screens"]:
                # tmux can expose the border before all item rows are painted.
                lines = wait(
                    run,
                    lambda s: showing(s, screen["title"])
                    and all(token in "\n".join(s[:-2]) for token in screen["visible"]),
                )
                frames.append(visible(screen, lines[:-2]))
                keys(run, screen["keys"])
            dismissed(run)
            result = None if c["command"] == "JumpBuffer" else invoke(run, "Report")
            revision, text = invoke(run, "Inspect").split("|", 1)
            # Sample the active filename after the independent snapshot command
            # has passed the preceding dialog handler in the dispatch queue.
            state = rows(run)
            active = next((p for p in FILES if p in state[-2]), None)
            require(active and "[+]" not in state[-2], c["name"] + " changed the file")
            end(run)
        require(
            all((root / p).read_bytes() == s.encode() for p, s in FILES.items()), "implicit write"
        )
        return dict(
            name=c["name"],
            frames=frames,
            result=result,
            active=active,
            text=json.loads(text),
            revision=int(revision),
            dialog=any("┌" in r for r in state[:-2]),
        )


def snapshot():
    return {
        **previous_snapshot(),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for folder in (HERE, ROOT / "examples/dialogs")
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
                    raise RuntimeError("private dialog comparison failed") from None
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
