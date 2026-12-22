"""Separate static SDK references, Red fixture calls and actual terminal outcomes."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_g import PLUGINS, ENTRIES, install
from reference_g import ROOT, WORK, PROFILES, fixed, original, digest, red, environment
from diagnostics import inputs
from verify_g import (
    host,
    verify,
    require,
    launch,
    start,
    command,
    invoke,
    keys,
    wait,
    showing,
    dismissed,
    end,
)

FILES = {"one.md": "one content\n", "two.lua": "two content\n"}
PICKERS = {"buffer_picker": "Buffers", "theme_browser": "Themes"}
EXPECTED = {
    "agent": "agent:model_rerouted",
    "barbecue": "editor:state_restored",
    "cool_search": "search:highlighted",
    "fidget": "lsp:progress",
    "git": "filesystem:changed:1502",
    "indent_guides": "editor:state_restored",
    "inlay_hints": "viewport:changed",
    "lsp_symbols": "lsp:progress",
    "neotree": "editor:panes_restore",
    "project_search": "workspace_search:first_match",
}


def static_map(owner, index):
    # Only literal SDK references from shipping source. A source location
    # does not show that the branch ran or that a callback succeeded.
    sources = [PLUGINS / ENTRIES[owner], *sorted((PLUGINS / owner).glob("*.lua"))]
    refs = defaultdict(list)
    unmatched = defaultdict(list)
    for path in sources:
        for n, line in enumerate(path.read_text().splitlines(), 1):
            if line.lstrip().startswith("--"):
                continue
            at = f"{path.relative_to(PLUGINS)}:{n}"
            for qualifier, key in re.findall(r"\b(red|ctx|util)\.([\w.]+)\s*(?=[({])", line):
                if qualifier == "util":
                    key = "util." + key
                if key.startswith("state."):
                    continue
                if key in index:
                    refs[index[key]].append(at)
                else:
                    unmatched[key].append(at)
            for event in re.findall(r'\b(?:red|ctx)\.on\(\s*"([^"]+)"', line):
                key = next(
                    (k for k in index if k.endswith("<id>") and event.startswith(k[:-4])), event
                )
                if key in index:
                    refs[index[key]].append(at)
                else:
                    unmatched[event].append(at)
    return dict(
        files={str(p.relative_to(PLUGINS)): digest(p.read_bytes()) for p in sources},
        references=dict(sorted(refs.items())),
        unmatched=dict(unmatched),
    )


def reference_probe(owner, mode):
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        root = Path(folder)
        entry = install(root, owner)
        for name, text in FILES.items():
            (root / name).write_text(text)
        commands = [c["name"] for c in original(root, mode, entry)["commands"]]
        test = subprocess.run(
            [red(mode), "plugin", "test", entry, "--json"],
            cwd=root,
            env=environment(root),
            capture_output=True,
            timeout=30,
            check=True,
        )
        suite = json.loads(test.stdout)["data"]
        require(suite["passed"] == len(suite["tests"]) > 0, "original plugin test failed")
        primary = commands[0] if commands else ""
        steps = []
        if owner == "cool_search":
            steps = [
                dict(event="search:highlighted", payload={}),
                dict(event="mode:changed", payload={"to": "Insert"}),
            ]
        result = dict(
            check="accepted",
            tests=sorted(suite["tests"]),
            commands=commands,
            primary=primary,
            events=steps,
        )
        try:
            d = original(root, mode, entry, primary, steps=steps, files=FILES)
            result.update(calls=d["calls"], dialog=d["dialog"])
        except ValueError as err:
            m = re.search(r"(\w+) requires a live service\.", str(err))
            if not m:
                raise
            result.update(needs_service=m.group(1))
        return result


def candidate(owner, primary, exe, worker, old=False):
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        root = Path(folder)
        entry = install(root, owner)
        for name, text in FILES.items():
            (root / name).write_text(text)
        args = [
            "--plugin-host",
            str(worker),
            "--grant-workspace",
            "buffer_picker/BufferPicker",
            *FILES,
        ]
        with launch(exe, root, args) as run:
            start(run)
            loaded = invoke(run, "plugin-load " + entry)
            if owner in EXPECTED:
                require(loaded == "Plugin load failed", owner + " registration changed: " + loaded)
                outcome = loaded
            elif owner == "session_restore":
                outcome = "Failed: session_restore"
                require(loaded in ("Loaded session_restore", outcome), loaded)
                if loaded != outcome:
                    wait(run, lambda s: outcome in s[-1])
            else:
                require(loaded == "Loaded " + owner, loaded)
                if old:
                    outcome = invoke(run, "plugin " + primary)
                    require(outcome == "Plugin command failed", outcome)
                else:
                    command(run, "plugin " + primary)
                    wait(run, lambda s: showing(s, PICKERS[owner]))
                    keys(run, ["Escape"])
                    dismissed(run)
                    outcome = "opened and dismissed " + PICKERS[owner]
            end(run)
        require(
            all((root / f).read_bytes() == v.encode() for f, v in FILES.items()), "unexpected write"
        )
        return outcome


def previous():
    fixed()
    info = json.loads((ROOT / "reports/phase-9.5-f/verified.json").read_bytes())["host"]
    exe = WORK / "phase-9.5-f-editor"
    worker = WORK / "phase-9.5-f-worker"
    require(
        digest(exe.read_bytes()) == info["builds"]["release"]["sha256"]
        and digest(worker.read_bytes()) == info["workers"]["release"],
        "previous pair changed",
    )
    results = {}
    for owner in ENTRIES:
        primary = reference_probe(owner, "release")["primary"]
        results[owner] = candidate(owner, primary, exe, worker, old=True)
    (WORK / "before.json").write_text(json.dumps(results, indent=2) + "\n")
    print(results)


def collect(scored):
    fixed()
    info = json.loads((WORK / ("verified.json" if scored else "public.json")).read_bytes())
    verify(info)
    diag = json.loads((WORK / "diagnostics.json").read_bytes())
    require(diag["sources"] == inputs(), "diagnostic sources changed")
    with (ROOT / "migration/phase95/coverage.tsv").open() as f:
        register = list(csv.DictReader(f, delimiter="\t"))
    index = {r["binding"]: r["kind"] + "/" + r["name"] for r in register}
    require(len(register) == 258 and len(ENTRIES) == 13, "unexpected pinned inventory")
    data = {}
    for owner in ENTRIES:
        d = static_map(owner, index)
        rust = [reference_probe(owner, m) for m in PROFILES]
        require(rust[0] == rust[1], owner + " profiles differ")
        d["red"] = rust[0]
        d["load_diagnostic"] = diag["results"][owner]
        reason = "unknown event " + EXPECTED[owner] if owner in EXPECTED else "registered"
        require(d["load_diagnostic"] == reason, owner + " load barrier changed")
        data[owner] = d
    for m in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = pool.map(
                lambda o: candidate(o, data[o]["red"]["primary"], host.program(m), host.worker(m)),
                data,
            )
            for o, result in zip(data, results, strict=True):
                data[o].setdefault("terminal", {})[m] = result
        print(m, "checked", len(data), "default plugin workflows", flush=True)
    verify(info)
    used = set().union(*(d["references"] for d in data.values()))
    report = dict(register=len(register), direct_references=len(used), plugins=data)
    (WORK / "inventory.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        "direct rows",
        len(used),
        "unmatched",
        sorted(set().union(*(d["unmatched"] for d in data.values()))),
    )


if __name__ == "__main__":
    if "--previous" in sys.argv[1:]:
        previous()
    else:
        collect("--scored" in sys.argv[1:])
