"""Collect public behavior at the Red Runtime boundary."""

from copy import deepcopy
from hashlib import sha256
import json
import subprocess
import tempfile

from build import WORK, observer


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return sha256(data).hexdigest()


def error_code(error):
    for sample, code in [
        ("already registered", "Plugin command conflict"),
        ("syntax error", "Plugin load failed"),
        ("agent commands require a result type", "Plugin load failed"),
        ("unknown plugin command", "Unknown plugin command"),
        ("plugin command has no user grant", "No user grant"),
        ("command has no agent declaration", "No agent declaration"),
        ("requires boolean", "Invalid arguments"),
        ("must return", "Invalid result"),
        ("read-only agent command cannot call", "Read-only violation"),
        ("runtime error", "Plugin command failed"),
    ]:
        if sample in error:
            return code
    raise ValueError("unclassified Red error: " + error[:150])


def project(steps, rows):
    result = []
    for step, row in zip(steps, rows, strict=True):
        commands = " ".join(f"{o}/{n}" for n, o in row["commands"]) or "No plugin commands"
        parts = [f"Failed: {owner}" for owner in row.get("failed", [])]
        for kind, text in row["effects"]:
            if kind not in ("Print", "PrintWarning"):
                raise ValueError(kind)
            parts.append(("Warning: " if kind == "PrintWarning" else "") + text)
        op = step["op"]
        if "error" in row:
            if parts:
                raise ValueError("unexpected effects on rejected operation")
            notice = error_code(row["error"])
        elif op == "agent":
            if parts:
                raise ValueError("agent emitted an editor action")
            notice = "Result: " + encode(row["result"]).decode()
        elif op in ("load", "unload"):
            if parts:
                raise ValueError("unexpected load effect")
            notice = ("Loaded " if op == "load" else "Unloaded ") + step["owner"]
        else:
            if not parts:
                raise ValueError("missing callback output")
            notice = " | ".join(parts)
        result.append(dict(commands=commands, notice=notice))
    return result


def original(profile, cases):
    # Keep the runtime's process-global dispatcher and script heaps isolated.
    return [[name, observe(profile, steps)] for name, steps in cases]


def observe(profile, steps):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        p = subprocess.run(
            [observer(profile)],
            cwd=d,
            input=encode(steps) + b"\n",
            capture_output=True,
            timeout=10,
            env=dict(
                HOME=d,
                XDG_CONFIG_HOME=d,
                XDG_CACHE_HOME=d,
                TMPDIR=d,
                PATH="/usr/bin:/bin",
                LANG="en_US.UTF-8",
            ),
        )
        if p.returncode:
            raise RuntimeError(p.stderr[-500:])
        return project(steps, json.loads(p.stdout))


def compare(a, b):
    if not a or len(a) != len(b):
        raise ValueError("case count")
    seen = set()
    for (key, expected), (other, actual) in zip(a, b, strict=True):
        if key != other or key in seen:
            raise ValueError("case order or duplicate")
        seen.add(key)
        if encode(expected) != encode(actual):
            raise ValueError(f"{key}: {actual!r} instead of {expected!r}")


def challenge(results):
    rejected = []
    for label, name, field, value in [
        ("wrong greeting", "hello", "notice", "Hello, world"),
        ("denied call ran", "denied", "notice", "Result: 2"),
        ("wrong type", "wrong-result", "notice", "Invalid arguments"),
        ("stale registration", "reload", "commands", "demo/SayHello"),
        ("reversed effects", "ordered", "notice", "three | two | one"),
        ("lost listener", "isolate", "notice", "Failed: a"),
        ("lost dirty state", "dirty", "notice", "Result: 0"),
        ("shared agent state", "fresh", "notice", "Result: 2"),
    ]:
        copy = deepcopy(results)
        dict(copy)[name][-1][field] = value
        try:
            compare(results, copy)
        except ValueError:
            rejected.append(label)
        else:
            raise ValueError("missed defect: " + label)
    for name, modified in [
        ("missing case", results[:-1]),
        ("duplicate", results[:-1] + results[:1]),
    ]:
        try:
            compare(results, modified)
        except ValueError:
            rejected.append(name)
    if len(rejected) != 10:
        raise ValueError("comparator accepted malformed records")
    return rejected
