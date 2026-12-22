"""Replay actual picker callbacks with controlled replies to the isolated VM."""

from pathlib import Path
import sys
import subprocess
import tempfile
import json
from io import BytesIO

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_g import PLUGINS
from verify_g import host, require
from wire import run, frame, environment
from reference_g import WORK


def long_chain(exe, messages):
    # A full command's worth of picker frames can saturate both macOS
    # pipes. Supply the scripted answers from a file so output always drains.
    with tempfile.TemporaryDirectory(dir=WORK) as d, tempfile.TemporaryFile(dir=d) as file:
        file.writelines(map(frame, messages))
        file.seek(0)
        out = subprocess.run(
            [exe],
            stdin=file,
            capture_output=True,
            check=True,
            cwd=d,
            env=environment(Path(d)),
            timeout=6,
        )
    stream = BytesIO(out.stdout)
    replies = []
    while line := stream.readline():
        require(line.startswith(b"Content-Length: ") and stream.readline() == b"\r\n", "bad frame")
        replies.append(json.loads(stream.read(int(line.split(b":")[1]))))
    return replies


def reply(n, value):
    return dict(id=2, call=n, response=dict(ok=True, value=value))


def command(owner, name):
    load = dict(
        id=1,
        op="load",
        owner=owner,
        source=(PLUGINS / (owner + ".lua")).read_text(),
        language="lua",
    )
    return [load, dict(id=2, op="command", name=name)]


def check(exe):
    setup = command("buffer_picker", "BufferPicker")
    files = [
        dict(
            id=i,
            name=name,
            path="/root/" + name,
            display_path=name,
            line=3,
            column=5,
            active=i == 5,
            alternate=i == 11,
            dirty=i == 11,
        )
        for i, name in [(5, "a/same.lua"), (11, "b/same.lua")]
    ]
    setup.append(reply(1, dict(buffers=files)))
    toggle = dict(action="toggle_preview", index=2, query="same")
    pick = run(exe, [*setup, reply(2, toggle), reply(3, toggle), reply(4, 2), reply(5, None)])
    require(
        [r["method"] for r in pick[1:-1]]
        == ["GetEditorInfo", "OpenPicker", "OpenPicker", "OpenPicker", "OpenBufferById"],
        "callback order",
    )
    first, off, on = [r["params"] for r in pick[2:5]]
    require(
        first["selection"] == "buffer:11" and first["status"] == "2 buffers · 1 modified",
        "alternate",
    )
    require(all("data" not in row for row in first["items"]), "private data crossed boundary")
    require(
        on == dict(first, query="same", continuation=3)
        and off["continuation"] == 2
        and not any("preview" in r for r in off["items"]),
        "preview toggle",
    )
    require(
        pick[-2]["params"] == dict(id=11) and pick[-1] == dict(id=2, effects=[]),
        "wrong callback id",
    )
    for direction in ("vertical", "horizontal"):
        result = run(
            exe, [*setup, reply(2, dict(toggle, action="open_" + direction)), reply(3, None)]
        )
        location = dict(path="/root/b/same.lua", line=3, column=5, column_encoding="utf8-byte")
        require(
            result[-2]
            == dict(
                id=2,
                call=3,
                method="OpenLocation",
                params=dict(location=location, direction=direction),
            )
            and result[-1] == dict(id=2, effects=[]),
            "split did not close",
        )
    bad = [
        dict(toggle, index=0),
        dict(toggle, index=3),
        dict(toggle, action="other"),
        dict(toggle, index=1.2),
        dict(toggle, query=False),
        dict(toggle, value=1),
        dict(toggle, index="2"),
    ]
    for invalid in bad:
        result = run(exe, [*setup, reply(2, invalid)])
        require(
            len(result) == 4
            and result[-1] == dict(id=2, error="Plugin command failed", effects=[]),
            "unchecked action",
        )
    for value in (None, True):
        result = run(exe, [*command("theme_browser", "ThemeBrowser"), reply(1, value)])
        require(
            result[1:]
            == [dict(id=2, call=1, method="OpenThemeBrowser", params={}), dict(id=2, effects=[])],
            "theme prompt",
        )
    # Every update consumes a new request number. A long chain cannot bypass the turn cap.
    result = long_chain(
        exe,
        [
            *setup,
            *(reply(i, toggle) for i in range(2, 33)),
            dict(setup[1], id=3),
            dict(setup[2], id=3),
            dict(reply(2, None), id=3),
        ],
    )
    require(
        [r["call"] for r in result[1:33]] == list(range(1, 33))
        and result[33].get("error") == "Plugin command failed"
        and [r["method"] for r in result[34:-1]] == ["GetEditorInfo", "OpenPicker"]
        and result[-1] == dict(id=3, effects=[]),
        "call cap",
    )


if __name__ == "__main__":
    for mode in ("debug", "release"):
        check(host.worker(mode))
        print(
            mode,
            "picker reply identity, query, preview, splits, rejection, turn cap and themes passed",
        )
