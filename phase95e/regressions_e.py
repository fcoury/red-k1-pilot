"""Replay service controls and the independently found edge cases."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference_e import PROFILES, observe
from verify_e import WORK, compare, fixed, host, record, verify
from cases_e import timed, timer, stream, query, case, content


def examples():
    yield timed(
        "zero-cancel",
        """local id=ctx.time.set_timeout(0)
names[id]="late";ctx.time.cancel_timeout(id);add("ok")""",
    )
    yield timed(
        "cancel-repeated",
        """local id=ctx.time.set_timeout(10)
ctx.time.cancel_timeout(id);add(type(ctx.time.cancel_timeout(id)))""",
    )
    yield timed("cancel-unknown", 'add(type(ctx.time.cancel_timeout("not-owned")))')
    yield timed("decimal-delay", 'local id=ctx.time.set_timeout("2");names[id]="two"')
    yield timed("fractional-delay", 'local id=ctx.time.set_timeout(1.9);names[id]="one"')
    yield timed(
        "same-key-debounce",
        """for i=1,6 do
 ctx.time.debounce("same",35,function()add(i)end)
end""",
        ms=200,
    )
    yield timed(
        "debounce-return-count",
        """add(select("#",ctx.time.debounce("a",10,function()add("n")end)))""",
    )
    yield timed("event-clock", timer(10, "time"), "if token then add(type(ctx.time.now()))end")
    yield timed(
        "later-callback",
        """local id=ctx.time.set_timeout(10)
red.on("timeout:callback",function(_,e) if e.timer_id==id then add("dynamic") end end)""",
    )
    yield timed(
        "separate-listeners",
        timer(20, "one"),
        init='red.on("timeout:callback",function(_,e) if names[e.timer_id] then add("two") end end)',
    )
    # JSON's ASCII-only escape for snow is not Lua syntax.
    argv = stream("argument-literals", ["ok"], args=["雪", "", '"quoted"', "--option", "*.txt"])
    argv["source"] = argv["source"].replace(r"\u96ea", "雪")
    yield argv
    yield stream("empty-line", [""])
    yield stream("stderr-tail", ["warning"], channel="stderr", newline=False, direct=True)
    yield stream("high-status", ["line"], code=254)
    yield stream("spaces", ["  middle text  ", "done"])
    yield stream("ordered", [str(i) for i in range(8)])
    yield stream("multibyte-tail", ["α", "文", "🌙"], newline=False, direct=True)
    yield content("scalar-offsets", "a雪👋a hit hit", 32)
    yield content("callback-offsets", "ñø hit hit", 11, True)
    yield query(
        "empty-directory",
        "ListDirectory",
        'list_directory("sub"',
        dict(path="sub", entries=[], error=None, truncated=False),
        'v.path.."/"..#v.entries.."/"..tostring(v.truncated)',
        {"sub/.ignore": "ignored\n", "sub/.hidden": "skip"},
    )
    yield query(
        "nested-list",
        "ListDirectory",
        'list_directory("./a/b"',
        dict(
            path="./a/b",
            entries=[dict(name="file", path="./a/b/file", kind="file")],
            error=None,
            truncated=False,
        ),
        'v.entries[1].path.."/"..v.entries[1].kind',
        {"a/b/file": "data"},
        True,
    )
    yield query(
        "empty-result",
        "SearchWorkspaceContent",
        'search_content({pattern="missing",regex=false}',
        dict(total=0, items=[], truncated=False, error="", preview_enabled=True),
        'v.total.."/"..#v.items.."/"..tostring(v.preview_enabled).."/"..tostring(v.truncated)',
        {"file": "test"},
    )
    yield query(
        "filter-case",
        "SearchWorkspaceContent",
        'search_content({pattern="UP",regex=false}',
        dict(total=1, items=[dict(label="data.txt", detail="UP")]),
        'v.total.."/"..v.items[1].detail',
        {"data.txt": "up\nUP\n"},
    )

    yield timed("number-key", 'ctx.time.debounce(2,10,function()add("n")end)')
    yield timed(
        "timer-type",
        'add(select("#",ctx.time.now()));add(select("#",ctx.time.cancel_timeout("x")))',
    )
    yield timed(
        "store-returns",
        """add(select("#",ctx.storage.set("x",0)))
add(select("#",ctx.storage.read("x")))
add(select("#",ctx.config.read("theme")))""",
    )
    for name, expr in [("stop-count", "h.stop()"), ("kill-count", "ctx.process.kill(h.id)")]:
        yield case(
            name,
            "",
            """local h=ctx.process.stream({command="localtool"},function() end)
add(select("#",""" + expr + """));done=true""",
            [],
            tool=dict(lines=[], args=[], code=0, channel="stdout", newline=False),
        )
    for path, err in [
        ("doc.md", "path is not a directory"),
        ("missing", "No such file or directory (os error 2)"),
    ]:
        for callback in [False, True]:
            yield query(
                f"error-{path}-{callback}",
                "ListDirectory",
                f'list_directory("{path}"',
                dict(path=path, entries=[], truncated=False, error=err),
                'v.path.."/"..#v.entries.."/"..v.error',
                {},
                callback,
            )
    for name, method, expr, value in [
        (
            "list-count",
            "ListDirectory",
            'ctx.workspace.list_directory(".")',
            dict(path=".", entries=[], error=None, truncated=False),
        ),
        (
            "search-count",
            "SearchWorkspaceContent",
            'ctx.workspace.search_content{pattern="hit",regex=false}',
            dict(items=[], total=0, error="", truncated=False),
        ),
    ]:
        yield case(
            name,
            "",
            'add(select("#",' + expr + "));done=true",
            [dict(reply=method, value=value)],
            defer=[method],
            files={},
        )
    yield query(
        "preview-offsets",
        "SearchWorkspaceContent",
        'search_content({pattern="hit",regex=false}',
        dict(preview_enabled=True, items=[dict(preview=dict(column=3, matches=[[3, 6], [7, 10]]))]),
        'tostring(v.preview_enabled).."/"..v.items[1].preview.column.."/"..v.items[1].preview.matches[2][1]',
        {"t": "雪hit hit"},
        True,
    )


def main():
    fixed()
    receipt = "verified.json" if "--scored" in sys.argv else "public.json"
    info = json.loads((WORK / receipt).read_bytes())
    verify(info)
    cases = list(examples())
    refs = [[observe(profile, c) for c in cases] for profile in PROFILES]
    compare(*refs)
    reports = {}
    for mode in host.MODES:
        with ThreadPoolExecutor(max_workers=3) as pool:
            actual = list(
                pool.map(lambda c: record(host.program(mode), host.worker(mode), c), cases)
            )
        compare(refs[0], actual)
        reports[mode] = [c["name"] for c in cases]
        print(mode, len(actual), "review journeys matched", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
