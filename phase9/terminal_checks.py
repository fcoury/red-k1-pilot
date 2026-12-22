"""Drive the production editor. Observe registration and effects after every step."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, WORK

sys.path.append(str(ROOT / "phase8"))
from terminal import launch, start, send, wait


def command(run, text):
    send(run, ":" + text)
    wait(run, lambda r: r[-1].strip() == ":" + text)
    run("send-keys", "-t", "pilot", "Enter")


def notice(run):
    def done(screen):
        value = screen[-1].strip()
        return (
            value
            and not value.startswith(":")
            and value not in ("Working...", "Loading...", "Running...")
        )

    return wait(run, done)[-1].strip()


def end(run, action="qa!"):
    command(run, action)
    until = time.monotonic() + 5
    while time.monotonic() < until:
        status = run(
            "display-message", "-p", "-t", "pilot", "#{pane_dead} #{pane_dead_status}"
        ).strip()
        if status == "1 0":
            return
        if status.startswith("1 "):
            break
        time.sleep(0.02)
    raise RuntimeError("unexpected terminal exit " + status)


@contextmanager
def project():
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "a.txt").write_bytes(b"one\n")
        (root / "b.txt").write_bytes(b"two\n")
        yield root


def invoke(run, text):
    command(run, text)
    return notice(run)


def record(program, worker, pair):
    name, steps = pair
    flags = ["--plugin-host", str(worker)]
    for grant in sorted({g for step in steps for g in step.get("grants", [])}):
        flags += ["--grant", grant]
    records = []
    active = set()
    with project() as root:
        with launch(program, root, flags + ["a.txt", "b.txt"]) as run:
            start(run)
            for step in steps:
                op = step["op"]
                owner = step.get("owner")
                if op == "load":
                    path = root / step["path"]
                    path.write_text(step["source"])
                    text = (
                        "plugin-reload " + owner if owner in active else "plugin-load " + path.name
                    )
                    value = invoke(run, text)
                    if value == "Loaded " + owner:
                        active.add(owner)
                elif op == "command":
                    value = invoke(run, "plugin " + step["input"])
                elif op == "unload":
                    value = invoke(run, "plugin-unload " + owner)
                    active.discard(owner)
                elif op == "agent":
                    if step["info"]["buffers"][0]["dirty"]:
                        send(run, "iX<Esc>")
                        wait(run, lambda r: "Xone" in r[0] and "[+]" in r[-2])
                    args = " ".join(
                        f"{k}={v if isinstance(v,str) else json.dumps(v)}"
                        for k, v in step["args"].items()
                    )
                    value = invoke(
                        run, ("agent " + owner + "/" + step["name"] + " " + args).strip()
                    )
                elif op == "event":
                    if step["name"] == "file:saved":
                        command(run, "w")
                        wait(run, lambda r: not r[-1].startswith(":"))
                    else:
                        send(run, "iX<Esc>")
                        wait(run, lambda r: "Xone" in r[0])
                    end_time = time.monotonic() + 5
                    while True:
                        value = invoke(run, "plugin-log")
                        if value != "No plugin messages" or time.monotonic() >= end_time:
                            break
                        time.sleep(0.02)
                else:
                    raise ValueError(op)
                records.append(dict(notice=value, commands=invoke(run, "plugins")))
            end(run)
        if (root / "a.txt").read_bytes() != b"one\n" or (root / "b.txt").read_bytes() != b"two\n":
            raise ValueError("unexpected document write")
    return [name, records]


def batch(program, worker, cases):
    def one(case):
        try:
            return record(program, worker, case)
        except Exception as e:
            raise RuntimeError(f"failed journey {case[0]}") from e

    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(one, cases))
