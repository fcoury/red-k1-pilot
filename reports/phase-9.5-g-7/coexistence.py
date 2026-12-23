"""Supplemental check for three independently granted Lua plugins sharing a terminal."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g7"))
from reference_y import (
    WORK,
    PLUGIN,
    install,
    launch,
    start,
    wait,
    command,
    showing,
    respond,
    keys,
    end,
    fixed,
)
from cases_y import case, functions, DOC
from verify_y import host, verify, require
import tempfile


def check(exe, worker):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        cfg, server, flags = install(root, case("together"), worker)
        # Only the disposable copy knows about the progress triggers.
        body = server.read_text()
        marker = "while True:\n"
        require(body.count(marker) == 1, "fixture loop changed")
        server.write_text(
            body.replace(
                marker,
                marker + """
    for stage in ("begin","end"):
        signal=root/stage
        if signal.exists():
            signal.unlink()
            send(method="$/progress",params=dict(token="demo",value=dict(kind=stage,title="Indexing")))
""",
            )
        )
        for owner, grant in (("indent_guides", "viewport"), ("fidget", "progress")):
            name = owner + ".lua"
            (root / name).write_bytes((PLUGIN.parent / name).read_bytes())
            flags += ["--plugin", name, "--grant-" + grant, owner]
        with launch(exe, root, [*flags, "sample.rs"], settings=cfg) as run:
            start(run)
            wait(
                run,
                lambda s: "Loaded fidget" in s[-1] and (root / "opened").exists() and "│" in s[1],
            )
            (root / "begin").touch()
            wait(run, lambda s: "Indexing" in s[-4])
            command(run, "LspDocumentSymbols")
            wait(run, lambda s: (root / "request-0").exists())
            respond(root, result=functions())
            wait(run, showing)
            (root / "end").touch()
            keys(run, ["Down", "Enter"])
            wait(
                run,
                lambda s: not showing(s)
                and "7:4" in s[-2]
                and "│" in s[1]
                and "Completed Indexing" in s[-4]
                and "✔" in s[-3],
            )
            end(run)
        require((root / "sample.rs").read_bytes() == DOC.encode(), "unexpected write")


if __name__ == "__main__":
    fixed()
    info = json.loads((WORK / "verified.json").read_bytes())
    verify(info)
    for mode in host.MODES:
        check(host.program(mode), host.worker(mode))
        print(mode, "guides, progress, symbol jump and clean exit passed")
    verify(info)
