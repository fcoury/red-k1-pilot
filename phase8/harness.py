"""Local-only reference comparison. Process state is scoped to temporary roots."""

from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from build import HERE, ROOT, WORK, oracle, PROFILES
from terminal import RED, environment, launch, rows, send, start, wait


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return sha256(data).hexdigest()


def tool(root, name):
    dest = root / name
    dest.write_text(
        f"#!{sys.executable} -B\n" + (HERE / (name + ".py")).read_text().split("\n", 1)[1]
    )
    dest.chmod(0o700)
    return dest


@contextmanager
def project(files):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        workspace = root / "project"
        workspace.mkdir()
        for name, content in files.items():
            file = workspace / name
            if not file.resolve().is_relative_to(workspace):
                raise ValueError("nonlocal fixture")
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(content.encode() if isinstance(content, str) else content)
        yield root, workspace


def events(root):
    path = root / "events.jsonl"
    if not path.exists():
        return []
    result = [
        json.loads(line)
        for line in path.read_bytes().splitlines(keepends=True)
        if line.endswith(b"\n")
    ]
    if any(x["method"] == "error" for x in result):
        raise RuntimeError("server rejected protocol")
    return result


def until(root, check, timeout=6):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        messages = events(root)
        if check(messages):
            return messages
        time.sleep(0.01)
    raise TimeoutError(f"fixture received {[x['method'] for x in events(root)]}")


def observe_sync(program, sync):
    text = "a👋b\nnext\n"
    with project({"sample.rs": text}) as (root, workspace):
        exe = tool(root, "server")
        (root / "options.json").write_bytes(encode(dict(sync=sync)))
        original = program.name == "red"
        args = ["sample.rs"] if original else ["--lsp", str(exe), "sample.rs"]
        with launch(program, workspace, args, server=exe if original else None) as run:
            start(run)
            until(root, lambda log: any(r["method"] == "textDocument/didOpen" for r in log))
            send(run, "lliX")
            until(root, lambda log: any(r.get("text") == "a👋Xb\nnext\n" for r in log))
            send(run, "漢")
            until(root, lambda log: any(r.get("text") == "a👋X漢b\nnext\n" for r in log))
            send(run, "<Esc>")
            send(run, "u")
            result = until(root, lambda log: sum(r.get("text") == text for r in log) >= 2)
            send(run, ":q!")
            run("send-keys", "-t", "pilot", "Enter")
            wait_quit(run)
        trace = []
        for entry in result:
            if entry["method"] not in ("textDocument/didOpen", "textDocument/didChange"):
                continue
            if entry["uri"] != (workspace / "sample.rs").as_uri():
                raise ValueError("wrong URI")
            trace.append({k: entry[k] for k in ("method", "text", "changes") if k in entry})
        return trace


def wait_quit(run):
    end = time.monotonic() + 5
    while time.monotonic() < end:
        result = run(
            "display-message", "-p", "-t", "pilot", "#{pane_dead} #{pane_dead_status}"
        ).strip()
        if result == "1 0":
            return
        if result.startswith("1"):
            break
        time.sleep(0.025)
    raise ValueError(f"unexpected exit: {result}")


def reference(profile, requests, files):
    with project(files) as (root, workspace):
        formatter = tool(root, "formatter")
        env = environment(root)
        env["PILOT_FORMATTER"] = str(formatter)
        p = subprocess.run(
            [oracle(profile)],
            cwd=workspace,
            env=env,
            input=b"".join(encode(r) + b"\n" for r in requests),
            capture_output=True,
            timeout=40,
        )
        if p.returncode:
            raise RuntimeError(p.stderr[-300:])
        data = [json.loads(line) for line in p.stdout.splitlines()]
        if [k for k, _ in data] != [r["id"] for r in requests]:
            raise ValueError("response order")
        return data


def colored(text, spans):
    result = [[0, 0] for _ in text.encode()]
    for start, end, fg, bold, italic in spans:
        if not 0 <= start <= end <= len(result):
            raise ValueError("bad highlight span")
        if fg:
            for i in range(start, end):
                result[i] = [int(fg[1:], 16), int(bold) + 2 * int(italic)]
    return result


def original(profile, cases, files):
    responses = {}
    for kind in ("syntax", "search", "edits", "format"):
        group = [c for c in cases if c["op"] == kind]
        for name, result in reference(profile, group, files):
            if name in responses:
                raise ValueError("duplicate result")
            responses[name] = result
    data = []
    for case in cases:
        result = responses[case["id"]]
        if case["op"] == "syntax":
            result = colored(case["text"], result)
        data.append([case["id"], result])
    return data


def compare(expected, observed):
    if not expected or len(expected) != len(observed):
        raise ValueError("record count")
    names = set()
    for (key, a), (name, b) in zip(expected, observed, strict=True):
        if key != name or key in names:
            raise ValueError("record order or duplicate")
        names.add(key)
        if encode(a) != encode(b):
            raise ValueError(f"{key}: {repr(a)[:160]} differs from {repr(b)[:160]}")


def challenge(data):
    labels = []

    def reject(label, mutate):
        rows = deepcopy(data)
        mutate(rows)
        try:
            compare(data, rows)
        except ValueError:
            labels.append(label)
        else:
            raise ValueError(f"accepted {label}")

    reject("stale style", lambda rows: dict(rows)["rust"][1].__setitem__(0, 0))
    reject("wrong byte", lambda rows: dict(rows)["smart"][0][2][0].__setitem__(0, 1))
    reject("wrong path", lambda rows: dict(rows)["case"][0].__setitem__(0, "other"))
    reject("failed cancellation", lambda rows: dict(rows)["cancel-search"].append("unexpected"))
    reject("wrong formatted text", lambda rows: dict(rows)["trim"].update(text="wrong"))
    reject("wrong error", lambda rows: dict(rows)["overlap"].update(error="other"))
    reject("stale change", lambda rows: dict(rows)["sync-1"][2].update(text="old"))
    reject(
        "UTF-16 boundary",
        lambda rows: dict(rows)["sync-2"][1]["changes"][0]["range"]["start"].update(character=2),
    )
    reject("event order", lambda rows: dict(rows)["sync-1"].reverse())
    reject("missing", lambda rows: rows.pop())
    reject("duplicate", lambda rows: rows.__setitem__(1, rows[0]))
    return labels
