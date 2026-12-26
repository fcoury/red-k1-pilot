"""A failed local conversion must leave the live command and editor usable."""

import json
import tempfile
from pathlib import Path
from check_codec import WORK, candidate, cases
from cases_c import package
from verify_c import write_package, launch, start, expect, end, rows

SAFE = """local function check(ctx)
    local text=ctx.json.encode(string.rep("x",65536))
    local v=ctx.json.decode(text)
    assert(#v==65536 and v==string.rep("x",65536))
    return text
end
red.command{name="TooLarge",run=function(ctx) ctx.ui.message(check(ctx)) end}
red.command{name="Ready",run=function(ctx) ctx.ui.message("local "..#check(ctx)) end}"""


def test(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        doc = root / "unchanged.txt"
        doc.write_text("original\n")
        live = package("active", "check(ctx)", init=SAFE)["files"]
        write_package(root / "pkg", live)
        probes = {c["name"]: c["files"] for c in cases() if c["invalid"]}
        with launch(exe, root, ["--plugin-host", str(vm), doc.name]) as run:
            start(run)
            expect(run, "plugin-load pkg", "Loaded sample")
            expect(run, "Ready", "local 65538")
            # The same string is valid locally but cannot be emitted.
            expect(run, "TooLarge", "Plugin command failed")
            for key in ("array/load/false", "json.encode/load/mutual", "json.decode/load/trailing"):
                write_package(root / "pkg", probes[key])
                expect(run, "plugin-reload sample", "Plugin load failed")
                expect(run, "Ready", "local 65538")
            for key in (
                "array/handler/null",
                "json.encode/handler/cycle",
                "json.decode/handler/bytes",
            ):
                files = probes[key].copy()
                files["src/main.lua"] += "\n" + SAFE
                write_package(root / "pkg", files)
                expect(run, "plugin-reload sample", "Loaded sample")
                expect(run, "Check", "Plugin command failed")
                expect(run, "Ready", "local 65538")
            expect(run, "plugin-unload sample", "Unloaded sample")
            expect(run, "plugins", "No plugin commands")
            assert "[+]" not in rows(run)[-2]
            end(run)
        assert doc.read_text() == "original\n"
    return [
        "message-limit",
        "array-load",
        "encode-load",
        "decode-load",
        "array-handler",
        "encode-handler",
        "decode-handler",
    ]


if __name__ == "__main__":
    host = candidate.host
    results = {}
    for mode in host.MODES:
        results[mode] = test(host.program(mode), host.worker(mode))
        print(mode, results[mode], flush=True)
    (WORK / "controls.json").write_text(json.dumps(results) + "\n")
