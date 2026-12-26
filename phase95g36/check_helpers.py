"""Use the package driver and frozen cohort runner for Lua helpers."""

import importlib.util
import json
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

from probes import API, HERE, ROOT, WORK, cases
import reference_c as rust
import verify_c as candidate
from baseline import compare, digest, encode, red, STORE

sys.path.insert(0, str(ROOT / "phase95g31"))
spec = importlib.util.spec_from_file_location("cohort", ROOT / "phase95g31/check.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.HERE, runner.WORK = HERE, WORK
runner.BASE, runner.TRACE = HERE / "baseline.json", HERE / "visible.jsonl"
runner.public = lambda: list(cases())
runner.variants = lambda seed: list(cases(seed))


def guard():
    rust.fixed()
    previous = ROOT / "reports/phase-9.5-g-35/earlier.json"
    receipt = json.loads(previous.read_bytes())
    host = candidate.host
    host.verify_builds(json.loads((host.WORK / "public.json").read_bytes()))
    for mode in host.MODES:
        assert digest(host.program(mode).read_bytes()) == receipt["builds"][mode]
        vm = host.worker(mode)
        assert digest(vm.read_bytes()) == receipt["workers"][vm.parent.name]
    source = ROOT / "native/plugins/src/values.lua"
    assert source.read_bytes() == (ROOT / "reference/src/plugin/lua/values.lua").read_bytes()
    files = [
        source,
        previous,
        API,
        runner.__file__,
        rust.__file__,
        candidate.__file__,
        rust.HERE / "cases_c.py",
        HERE / "probes.py",
        HERE / "contract.md",
        __file__,
    ]
    return {str(Path(p).resolve().relative_to(ROOT)): digest(Path(p).read_bytes()) for p in files}


def rejection(profile, c):
    # Phase C normalizes all failures to load failures. Here the distinction
    # matters, so require the original check to succeed for a handler error.
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        rust.write_package(root / "pkg", c["files"])
        load = "/load/" in c["name"]
        if load:
            args = ["check", "pkg"]
        else:
            catalog = rust.request(profile, root, "check", "pkg")
            assert catalog["id"] == "sample" and [x["name"] for x in catalog["commands"]] == [
                "Check"
            ]
            args = ["try", "pkg", "Check"]
        p = subprocess.run(
            [red(profile), "plugin", *args, "--json"],
            cwd=root,
            env=rust.environment(root),
            capture_output=True,
            timeout=10,
        )
        result = json.loads(p.stdout)
        assert p.returncode == 1 and not result["ok"]
        error = result["diagnostic"]
        assert error["code"] == "plugin_check_failed" and "red/values.lua:" in error["message"]
        return dict(name=c["name"], error="load" if load else "handler")


def record(exe, c, vm):
    if vm:
        row = candidate.record(exe, vm, c)
        if row.get("error") == "Plugin load failed":
            return dict(name=c["name"], error="load")
    elif c["invalid"]:
        return rejection(exe.parent.name, c)
    else:
        row = rust.observe(exe.parent.name, c)
    assert row["name"] == c["name"] and row["owner"] == "sample" and row["commands"] == ["Check"]
    if row["result"] == "Plugin command failed":
        return dict(name=c["name"], error="handler")
    values = json.loads(row["result"])
    assert type(values) is list and values
    return dict(name=c["name"], values=values)


def challenge(rows):
    error = next(i for i, r in enumerate(rows) if r.get("error") == "load")
    bad = [
        rows[:-1],
        rows + [rows[0]],
        rows[1:] + rows[:1],
        [dict(rows[0], name=rows[1]["name"]), *rows[1:]],
        [dict(rows[0], values=[1, *rows[0]["values"][1:]]), *rows[1:]],
        [*rows[:error], dict(rows[error], error="handler"), *rows[error + 1 :]],
    ]
    for probe in bad:
        try:
            compare(rows, probe)
        except ValueError:
            continue
        raise AssertionError("accepted altered outcome")
    return len(bad)


def receipts(inputs, rows):
    pairs = {c["name"]: digest(encode([c, row])) for c, row in zip(inputs, rows, strict=True)}
    assert len(pairs) == len(inputs)
    return pairs


def freeze():
    assert not runner.BASE.exists() and not runner.TRACE.exists()
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="util-g36-"))
    seed = secrets.token_bytes(32)
    (folder / "seed").write_bytes(seed)
    data = dict(inputs=guard(), cohort=folder.name, seed=digest(seed))
    for group, inputs in (("public", runner.public()), ("reserved", runner.reserved(data))):
        expected = None
        for profile in rust.PROFILES:
            for _ in range(2):
                rows = runner.run(red(profile), None, inputs)
                if expected is None:
                    expected = rows
                compare(expected, rows)
            print(group, profile, len(inputs), "twice", flush=True)
        for a, b in zip(inputs, expected, strict=True):
            assert a["name"] == b["name"] and a["invalid"] == ("error" in b)
        data[group] = receipts(inputs, expected)
        if group == "public":
            data["faults"] = challenge(expected)
            trace = b"".join(encode(r) + b"\n" for r in expected)
            data["trace"] = digest(trace)
            i = next(i for i, r in enumerate(expected) if r["name"] == "util.copy/handler/value")
            c = inputs[i]
            guest = c["files"]["src/main.lua"]
            c["files"]["src/main.lua"] = guest.replace("f(a)", "{key=a.key,inner={N}}")
            mutant = record(red("release"), c, None)
            assert mutant["values"][3:] == ["absent", False, False]
            assert mutant != expected[i]
    assert data["inputs"] == guard()
    runner.TRACE.write_bytes(trace)
    runner.BASE.write_text(json.dumps(data, indent=2) + "\n")
    runner.fixed()


runner.record, runner.guard, runner.challenge, runner.receipts = record, guard, challenge, receipts

if __name__ == "__main__":
    WORK.mkdir(exist_ok=True, parents=True)
    if "--freeze" in sys.argv:
        freeze()
    else:
        runner.check("--score" in sys.argv)
