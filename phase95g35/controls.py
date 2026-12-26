"""Additional K1 terminal probes with the existing process relay and private homes."""

import json
import sys
import subprocess
import tempfile
from pathlib import Path
from tree import (
    ROOT,
    WORK,
    public,
    setup,
    launch,
    start,
    wait,
    keys,
    command,
    end,
    frame,
    GRANT,
    red,
)
from terminal import configure, environment

sys.path.insert(0, str(ROOT / "phase95g30"))
from verify_combined import host
from live_ignored import relay

BROWSE = """local r=require("red")
r.on("panel:event:listing",function(_,ev)
  assert(ev.action=="close")
  r.ui.close_panel("listing")
  r.ui.focus_editor()
end)
r.command{name="Browse",run=function()
  r.ui.create_panel("listing",{side="left",width=24})
  r.ui.focus_panel("listing")
  r.workspace.list_directory(".",function(result)
    r.tree.update_directory("listing",".",{result},{"."},{},{},"",{})
  end)
end}"""


def exercise(exe, vm, case):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        home = Path(d)
        _, args, cfg = setup(home, public()[1], exe, vm)
        folder = home / "files"
        panel = "neotree"
        name = "NeoTree"
        if case == "absent":
            del args[-3:-1]
        if case == "generic":
            panel, name = "other", "Browse"
            (home / "other.lua").write_text(BROWSE)
            args[args.index("neotree.lua")] = "other.lua"
            args[args.index(GRANT[1])] = "other/Browse"
        (folder / "ok.txt").write_text("contents stay local")
        (folder / ".gitignore").write_text("ignored\n")
        (folder / "ignored").touch()
        (folder / "link").symlink_to(home / "note.txt")
        if case == "reorder":
            (folder / "a.txt").touch()
            path = home / "neotree/navigation.lua"
            key = "local entries = listing.entries"
            path.write_text(
                path.read_text().replace(key, key + "; entries[1],entries[2]=entries[2],entries[1]")
            )
        relay(home, [None, None], vm, "observe")
        peer = home / ".relay"
        args[args.index("--plugin-host") + 1] = str(peer)
        if case == "forged":
            peer.write_text(
                peer.read_text().replace(
                    "            alter(stage, reply)",
                    '            if reply.get("method") == "UpdateTreePanel": reply["params"]["count"] += 1',
                )
            )
        with launch(exe, home, args, settings=cfg) as run:
            start(run)
            wait(
                run,
                lambda s: ("Plugin load failed" if case == "absent" else "Loaded " + panel)
                in s[-1],
            )
            if case == "swap":
                folder.rename(home / "original")
                folder.mkdir()
                (folder / "secret").touch()
            command(run, name)
            error = {
                "absent": "Unknown plugin command",
                "swap": "File access denied",
                "forged": "Invalid dialog parameters",
                "reorder": "Plugin command failed",
            }.get(case)
            if error:
                wait(run, lambda s: error in s[-1] and s[0].strip() == "1 original")
            else:
                labels, index = frame(run, vm)
                assert labels == [["root", "files"], ["file", "ok.txt"]] and index == 0
                keys(run, ["j", "Enter", "adDrxyp/", "qx"])
                wait(run, lambda s: s[0].strip() == "1 original" and "[+]" not in s[-2])
                (folder / "added").mkdir()
                command(run, name)
                assert frame(run, vm)[0] == [labels[0], ["directory", "added"], labels[1]]
                keys(run, ["Escape"])
                wait(run, lambda s: s[0].strip() == "1 original")
                assert (folder / "ok.txt").read_text() == "contents stay local"
                assert sorted(p.name for p in folder.iterdir()) == [
                    ".gitignore",
                    "added",
                    "ignored",
                    "link",
                    "ok.txt",
                ]
            end(run)
        assert (home / "note.txt").read_text() == "original\nsecond\n"
        requests = [json.loads(s)[1] for s in (home / ".trace").read_text().splitlines()]
        responses = [
            m["response"]["value"] for m in requests if "response" in m and m["response"].get("ok")
        ]
        listings = [v for v in responses if v and "entries" in v]
        assert len(listings) == (int(case in ("forged", "reorder")) if error else 2)
        if not error:
            assert responses == [listings[0], None, listings[1], None]
        assert all(
            t not in str(responses) for t in ("ignored", "link", "secret", "contents stay local")
        )
        return case


def ordinary(exe, vm):
    with tempfile.TemporaryDirectory() as d:
        home = Path(d).resolve()
        case = next(c for c in public() if c["name"] == "case")
        program, args, cfg = setup(home, case, exe, vm)
        plugins = home if vm else home / "red/plugins"
        (plugins / "neotree.lua").write_text("""local r=require("red")
r.command{name="Names",run=function()
  r.workspace.list_directory(".",function(v)
    r.ui.message(v.entries[1].name.." / "..v.entries[2].name)
  end)
end}""")
        if vm:
            args[args.index(GRANT[-1])] = "neotree/Names"
        with launch(program, home, args, settings=cfg) as run:
            start(run)
            if vm:
                wait(run, lambda s: "Loaded neotree" in s[-1])
            command(run, "Names")
            wait(run, lambda s: s[-1].strip() == "éclair.txt / Émile.txt")
            end(run)
    return "ordinary"


def test(exe, vm):
    return [ordinary(exe, vm)] + [
        exercise(exe, vm, k) for k in ("allowed", "generic", "absent", "swap", "forged", "reorder")
    ]


if __name__ == "__main__":
    for profile in ("debug", "release"):
        ordinary(red(profile), None)
    result = {}
    for mode in host.MODES:
        result[mode] = test(host.program(mode), host.worker(mode))
        print(mode, result[mode], flush=True)
    (WORK / "controls.json").write_text(json.dumps(result) + "\n")
