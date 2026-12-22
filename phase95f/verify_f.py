"""Drive the K1 editor via a disposable provider and compare to Red's editor tools."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_f import (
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
    fixed,
    project,
    DOC,
)

sys.path.insert(0, str(ROOT / "phase95e"))
from verify_e import (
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
    invoke,
    expect,
    INSPECT,
    tool,
)
from verify_d import showing


def provider(root, calls=(), mode=None):
    (root / "scenario.json").write_bytes(encode({"calls": calls, "mode": mode}))
    return tool(root, (HERE / "peer.py").read_text())


def records(root, name):
    path = root / (name + ".jsonl")
    if not path.exists():
        return []
    data = path.read_bytes()
    return [json.loads(line) for line in data.split(b"\n")[:-1]]


def grants(exe, write=True):
    args = ["--agent-provider", str(exe), "--agent-read", DOC]
    if write:
        args += ["--agent-write", DOC]
    return args


def authorize(run, root, calls):
    # Synchronize to each distinct frame. A repeated read has the same
    # title and must never receive a second key for a previous decision.
    approvals = []
    for i, call in enumerate(calls):
        title = "Read doc.md?" if call["tool"] == "read_file" else "Save doc.md?"
        deadline = time.monotonic() + 7
        sent = False
        while len(records(root, "answers")) <= i:
            lines = rows(run)
            if time.monotonic() > deadline or "Agent failed" in lines[-1]:
                raise RuntimeError(f"tool {i} missing: {lines[-2:]}")
            if (
                not sent
                and len(records(root, "requests")) > i
                and showing(lines, title)
                and any("› Cancel" in r for r in lines)
            ):
                keys(run, ["y"])
                sent = True
            time.sleep(0.005)
        approvals.append(sent)
    return approvals


def record(exe, worker, c):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        doc = root / DOC
        doc.write_bytes(c["text"].encode())
        (root / "audit.lua").write_text(INSPECT)
        calls = c["calls"]
        if c.get("sequence"):
            calls = [dict(call, inspect_disk=True) for call in calls]
        peer = provider(root, calls)
        args = [
            *grants(peer),
            "--plugin-host",
            str(worker),
            "--plugin",
            "audit.lua",
            "--grant-documents",
            "audit/Inspect",
            DOC,
        ]
        with launch(exe, root, args) as run:
            start(run)
            wait(run, lambda s: "Loaded audit" in s[-1])
            command(run, "ask run")
            approvals = authorize(run, root, c["calls"])
            wait(run, lambda s: s[-1].strip() == "Agent: done")
            answers = records(root, "answers")
            require(len(answers) == len(c["calls"]), "missing answer")
            replies = []
            for i, (call, reply) in enumerate(zip(c["calls"], answers, strict=True)):
                if reply["ok"]:
                    require(approvals[i], "unapproved tool")
                    replies.append(reply["value"])
                else:
                    replies.append(dict(error=reply["error"]))
            rev, text = invoke(run, "Inspect").split("|", 1)
            state = rows(run)
            require(DOC in state[-2], "unexpected buffer switch")
            end(run)
        prompt = records(root, "host")[0]
        require(
            prompt["text"] == "run" and set(prompt) == {"session", "turn", "op", "text"},
            "extra context",
        )
        if c.get("sequence"):
            disk = records(root, "disk")
            steps = []
            previous = c["text"]
            revision = 0
            for reply, image in zip(replies, disk, strict=True):
                # Failed calls carry no revision. Preserve the last receipt,
                # check the bytes at each step, then verify the final token
                # against a separate editor snapshot.
                if reply.get("error"):
                    require(image == previous, "rejected call changed disk")
                else:
                    revision = reply["revision"]
                steps.append(dict(reply=reply, disk=image, revision=revision))
                previous = image
            require(revision == int(rev), "sequence revision mismatch")
            return dict(
                name=c["name"],
                steps=steps,
                text=json.loads(text),
                revision=int(rev),
                dirty="[+]" in state[-2],
                disk=doc.read_bytes().decode(),
            )
        return project(
            c["name"],
            replies,
            int(rev),
            "[+]" in state[-2],
            json.loads(text),
            doc.read_bytes().decode(),
        )


def snapshot():
    return {
        **previous_snapshot(),
        **{
            str(p.relative_to(ROOT)): digest(p.read_bytes())
            for folder in (HERE, ROOT / "examples/agent")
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
                    raise RuntimeError("private agent comparison failed") from None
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
