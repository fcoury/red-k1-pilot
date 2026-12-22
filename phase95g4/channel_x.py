"""Run the original shutdown hook and invalid variants through the framed VM."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_x import TRACE, WORK, fixed, host, require
from cases_x import PLUGIN
from wire import run


def load(source):
    return dict(id=1, op="load", owner="session_restore", language="lua", source=source)


def check(vm):
    sample = json.loads(TRACE.read_bytes().splitlines()[0])["snapshot"]
    sample.update(cwd="/isolated", saved_at=100)
    sample["window_layout"]["root"]["vx"] = 4
    clean = dict(
        index=1, path="/isolated/b.txt", dirty=False, cursor=dict(x=0, y=0), viewport_top=0
    )
    dirty = dict(clean, index=0, path="/isolated/a.txt", dirty=True)
    source = PLUGIN.read_text()
    init = load(source)
    ready = dict(id=2, op="event", name="editor:ready", payload={})
    # No startup files. Answer the request for a prior saved session first.
    reply = dict(id=2, call=1, response=dict(ok=True, value=dict(value=None)))
    frame = dict(id=3, op="capture", snapshot=dict(sample, buffers=[dirty, clean]))
    names = []
    for name, entries in [
        ("mixed", [dirty, clean]),
        ("empty", []),
        ("none-clean", [dirty]),
        ("clean", [clean]),
        ("unnamed", [dict(clean, path=None)]),
    ]:
        msg = dict(frame, snapshot=dict(sample, buffers=entries))
        out = run(vm, [init, ready, reply, msg])
        require(
            len(out) == 4
            and out[1]["method"] == "GetStorage"
            and out[2] == dict(id=2, effects=[])
            and out[3] == dict(id=3, capture=True),
            name,
        )
        names.append(name)
    call = 'ctx.storage.set("latest", snapshot)'
    for name, mutation in [
        ("dirty", source.replace("and not buffer.dirty", "and true")),
        ("wrong-key", source.replace(call, 'ctx.storage.set("other",snapshot)')),
        ("rewritten", source.replace(call, 'snapshot.cwd="/elsewhere"\n' + call)),
        ("different-path", source.replace(call, 'clean[1].path="forged"\n' + call)),
        ("missing", source.replace(call, "return")),
        ("duplicate", source.replace(call, call + "\n" + call)),
        ("after-error", source.replace(call, call + '\nerror("after")')),
        ("command", source.replace(call, call + "\nctx.documents.snapshot()")),
        ("no-hook", 'require("red").command{name="Test",run=function()end}'),
    ]:
        require(mutation != source, "fault did not apply")
        out = run(vm, [load(mutation), frame])
        require(len(out) == 2 and out[-1] == dict(id=3, capture=False), name)
        names.append(name)
    require(len(run(vm, [init, dict(id=2, op="exit")])) == 1, "legacy exit gained a reply")
    require(
        run(vm, [init, dict(frame, unused=True)])[-1] == dict(id=3, capture=False), "extra fields"
    )
    return names + ["legacy", "extra"]


if __name__ == "__main__":
    fixed()
    checks = {}
    for mode in ("debug", "release"):
        checks[mode] = check(host.worker(mode))
        print(mode, len(checks[mode]), "VM capture checks passed")
    (WORK / "channel.json").write_text(json.dumps(checks, indent=2) + "\n")
