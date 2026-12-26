"""Reuse the package and cohort drivers, with plain-text observations for the codec."""

import json
import sys
import tempfile
from pathlib import Path

from probes_codec import HERE, ROOT, WORK, cases

sys.path.insert(0, str(ROOT / "phase95g36"))
import check_helpers as prior
from check_helpers import rust, candidate, runner, red, compare, digest, encode

OLD = ROOT / "phase95g36"
runner.HERE, runner.WORK = HERE, WORK
runner.BASE, runner.TRACE = HERE / "baseline.json", HERE / "visible.jsonl"
runner.public = lambda: list(cases())
# New worker, fresh utility probes. Reuse the prior public trace separately.
runner.variants = lambda seed: [*cases(seed), *prior.cases(seed)]


def guard():
    rust.fixed()
    api = ROOT / "reference/src/plugin/host_api.json"
    names = {
        x["name"]
        for x in json.loads(api.read_bytes())["lua_helpers"]
        if x["phase"] == "any" and not x["name"].startswith("util.")
    }
    assert names == {"array", "json.encode", "json.decode"}
    paths = [
        api,
        runner.__file__,
        rust.__file__,
        candidate.__file__,
        rust.HERE / "cases_c.py",
        __file__,
        HERE / "probes_codec.py",
        HERE / "contract.md",
        ROOT / "reference/src/plugin/lua/mod.rs",
        ROOT / "reference/src/plugin/lua/value.rs",
        ROOT / "reference/crates/husk-runtime/src/value.rs",
        OLD / "check_helpers.py",
        OLD / "probes.py",
        OLD / "visible.jsonl",
        OLD / "baseline-v2.json",
    ]
    return {str(Path(p).resolve().relative_to(ROOT)): digest(Path(p).read_bytes()) for p in paths}


def record(exe, c, vm):
    name = c["name"]
    if name.startswith("util."):
        return prior.record(exe, c, vm)
    if vm:
        row = candidate.record(exe, vm, c)
        if row.get("error") == "Plugin load failed":
            return dict(name=name, error="load")
    elif c["invalid"]:
        with tempfile.TemporaryDirectory(dir=WORK) as d:
            root = Path(d)
            rust.write_package(root / "pkg", c["files"])
            catalog = rust.request(exe.parent.name, root, "check", "pkg")
            if catalog is None:
                return dict(name=name, error="load")
            assert catalog["id"] == "sample" and [x["name"] for x in catalog["commands"]] == [
                "Check"
            ]
            assert rust.request(exe.parent.name, root, "try", "pkg", "Check") is None
            return dict(name=name, error="handler")
    else:
        row = rust.observe(exe.parent.name, c)
    assert row["name"] == name and row["owner"] == "sample" and row["commands"] == ["Check"]
    if row["result"] == "Plugin command failed":
        return dict(name=name, error="handler")
    kind, length, text = row["result"].split("/", 2)
    assert len(text.encode()) == int(length) and kind in ("string", "boolean", "number")
    return dict(name=name, values=[kind, text])


def freeze():
    assert not runner.BASE.exists() and not runner.TRACE.exists()
    data = dict(
        inputs=guard(),
        cohort=(WORK / "cohort").read_text(),
        seed="0bdd1649977fa4aa857fe9f7a40767556f499ca911593807430706b0761d783c",
    )
    for group, inputs in (("public", runner.public()), ("reserved", runner.reserved(data))):
        expected = None
        for profile in rust.PROFILES:
            for _ in range(2):
                rows = runner.run(red(profile), None, inputs)
                if expected is None:
                    expected = rows
                compare(expected, rows)
            print(group, profile, len(inputs), "twice", flush=True)
        for c, row in zip(inputs, expected, strict=True):
            key, phase, _ = c["name"].split("/")
            assert row["name"] == c["name"]
            assert row.get("error") == (phase if c["invalid"] else None)
            if not key.startswith("util.") and row.get("values", [""])[0] == "boolean":
                assert row["values"][1] == "true"
        data[group] = runner.receipts(inputs, expected)
        if group == "public":
            data["faults"] = runner.challenge(expected)
            trace = b"".join(encode(r) + b"\n" for r in expected)
            data["trace"] = digest(trace)
            i = next(i for i, c in enumerate(inputs) if c["name"] == "array/handler/identity")
            c = inputs[i]
            src = c["files"]["src/main.lua"]
            c["files"]["src/main.lua"] = src.replace("local b=f(t)", "local b=f({N})")
            assert record(red("release"), c, None)["values"] == ["boolean", "false"]
    assert guard() == data["inputs"]
    runner.TRACE.write_bytes(trace)
    runner.BASE.write_text(json.dumps(data, indent=2) + "\n")
    runner.fixed()


def previous():
    runner.fixed()
    inputs = list(prior.cases())
    rows = list(map(json.loads, (OLD / "visible.jsonl").read_bytes().splitlines()))
    assert (
        runner.receipts(inputs, rows)
        == json.loads((OLD / "baseline-v2.json").read_bytes())["public"]
    )
    host = candidate.host
    info = json.loads((host.WORK / "public.json").read_bytes())
    host.verify_builds(info)
    for mode in host.MODES:
        compare(rows, runner.run(host.program(mode), host.worker(mode), inputs))
        print(mode, len(inputs), "prior utility probes passed", flush=True)
    host.verify_builds(info)


runner.guard, runner.record = guard, record
if __name__ == "__main__":
    if "--freeze" in sys.argv:
        freeze()
    elif "--previous" in sys.argv:
        previous()
    else:
        runner.check("--score" in sys.argv)
