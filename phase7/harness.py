"""Compare only real terminal observations and bytes of isolated local documents."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time

from terminal import WORK, launch, rows, send, start, wait


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def disk(root):
    return {file.name: file.read_bytes().hex() for file in sorted(root.glob("*.txt"))}


def observe(s, root):
    status = s[-2]
    pos = re.search(r"(\d+):(\d+)(?: \[(\d+)/(\d+)\])?\s*$", status)
    if not pos:
        raise ValueError(f"bad position {status!r}")
    label = re.search(r"(\[No Name\]|(?:two words|[\w-]+)\.txt)", status)
    if not label:
        raise ValueError(f"bad label {status!r}")
    return dict(
        rows=s[:-2],
        mode=status.strip().split()[0],
        label=label.group(1),
        dirty="[+]" in status,
        position=list(pos.groups()),
        disk=disk(root),
    )


def closed(run):
    deadline = time.monotonic() + 7
    while time.monotonic() < deadline:
        status = run(
            "display-message", "-p", "-t", "pilot", "#{pane_dead} #{pane_dead_status}"
        ).strip()
        if status.startswith("1"):
            if status != "1 0":
                raise RuntimeError(f"quit failed {status!r}")
            return 0
        time.sleep(0.025)
    raise RuntimeError(f"editor still running {rows(run)[-2:]}")


def step(run, action):
    if action.startswith(":"):
        send(run, action)
        wait(run, lambda s: s and action in s[-1])
        run("send-keys", "-t", "pilot", "Enter")
    elif action == "<Redo>":
        run("send-keys", "-t", "pilot", "C-r")
    elif action == "i<Paste><Esc>":
        send(run, "i")
        wait(run, lambda s: "INSERT" in s[-2])
        run("load-buffer", "-", stdin="bravo\ncharlie")
        run("paste-buffer", "-p", "-d", "-t", "pilot")
        wait(run, lambda s: "bravo" in s[0])
        send(run, "<Esc>")
    else:
        send(run, action)


def play(program, case):
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        root = Path(directory)
        for name, content in case["files"].items():
            if Path(name).name != name:
                raise ValueError("nonlocal fixture")
            (root / name).write_bytes(content.encode())
        with launch(program, root, list(case["args"]), case["settings"]) as run:
            states = [observe(start(run), root)]
            for index, action in enumerate(case["steps"]):
                if action == "<Replace>":
                    (root / "a.txt").write_bytes(b"foreign\n")
                    continue
                step(run, action)
                if index + 1 == len(case["steps"]):
                    states.append(dict(exit=closed(run), disk=disk(root)))
                    break
                name = case["name"]
                notice = None
                if action == ":q":
                    notice = ("unsaved", "unwritten changes")
                if action == ":w" and name == "conflict":
                    notice = ("changed", "changed on disk")
                if action == ":w b.txt":
                    notice = ("exists", "refusing to overwrite")
                if notice:
                    screen = wait(run, lambda s: notice[1] in s[-1].lower())
                elif action.startswith(":w"):
                    screen = wait(run, lambda s: "[+]" not in s[-2] and not s[-1].startswith(":"))
                elif action == ":e!":
                    screen = wait(run, lambda s: "[+]" not in s[-2] and not s[-1].startswith(":"))
                elif action in (":bn", ":bp", ":e b.txt", ":vsplit b.txt"):
                    label = "a.txt" if action == ":bp" else "b.txt"
                    screen = wait(run, lambda s: label in s[-2] and not s[-1].startswith(":"))
                elif action == ":split":
                    screen = wait(run, lambda s: "[2/2]" in s[-2])
                else:
                    before = states[-1]

                    def settled(s):
                        if not ("NORMAL" in s[-2] or "NOR 1/1" in s[-2]):
                            return False
                        position = re.search(r"(\d+):(\d+)(?: \[(\d+)/(\d+)\])?\s*$", s[-2])
                        return position and (
                            s[:-2] != before["rows"]
                            or ("[+]" in s[-2]) != before["dirty"]
                            or list(position.groups()) != before["position"]
                        )

                    screen = wait(run, settled)
                state = observe(screen, root)
                if notice:
                    state["error"] = notice[0]
                states.append(state)
        return dict(name=case["name"], states=states)


def replay(program, cases, private=False):
    def one(case):
        try:
            return play(program, case)
        except Exception as exc:
            if private:
                raise RuntimeError("reserved terminal failure") from None
            raise RuntimeError(f'{case["name"]}: {exc}') from exc

    with ThreadPoolExecutor(max_workers=4) as workers:
        return list(workers.map(one, cases))


def compare(left, right):
    if not left or len(left) != len(right):
        raise ValueError("case count")
    seen = set()
    for a, b in zip(left, right, strict=True):
        if a["name"] in seen or a["name"] != b["name"]:
            raise ValueError("case identity")
        seen.add(a["name"])
        if len(a["states"]) != len(b["states"]):
            raise ValueError("state count")
        if encode(a) != encode(b):
            for i, (s, t) in enumerate(zip(a["states"], b["states"])):
                for field in s.keys() | t.keys():
                    if s.get(field) != t.get(field):
                        raise ValueError(
                            f'{a["name"]} step {i} {field}: {repr(s.get(field))[:180]} != {repr(t.get(field))[:180]}'
                        )
            raise ValueError("record mismatch")


def challenge(original):
    result = []

    def reject(name, mutate):
        changed = deepcopy(original)
        mutate(changed)
        try:
            compare(original, changed)
        except ValueError:
            result.append(name)
        else:
            raise ValueError(f"accepted {name}")

    for field in ("dirty", "rows", "label", "position", "mode"):
        reject(field, lambda c: c[0]["states"][0].update({field: "wrong"}))
    reject("exit", lambda c: c[0]["states"][-1].update(exit=2))
    reject("disk", lambda c: c[0]["states"][-1].update(disk={"other.txt": "00"}))
    reject(
        "error",
        lambda c: next(s for r in c for s in r["states"] if "error" in s).update(error="bad"),
    )
    reject("missing frame", lambda c: c[0]["states"].pop())
    reject("missing case", lambda c: c.pop())
    reject("order", lambda c: c.reverse())
    reject("duplicate", lambda c: c.__setitem__(1, c[0]))
    return result
