"""Additional agent tool probes checked against Red's native editor dispatcher."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cases_f import case, read, write, apply, edit
from reference_f import PROFILES, observe, observer, environment, encode, cause, DOC
import tempfile
import subprocess
from verify_f import WORK, compare, fixed, host, record, verify


def examples():
    for name, text in [
        ("crlf", "a\r\nb\r\n"),
        ("cr", "one\rtwo\rthree"),
        ("last-line", "a\n\n"),
        ("multibyte", "β💡\n二\n"),
        ("no-newline", "abc"),
        ("empty", ""),
    ]:
        yield case("page-" + name, read(1, 1), read(2, 1), text=text)
    yield case("insert-eof", read(), apply(edit(0, 0, "end", 2)))
    yield case("insert-blank", read(), apply(edit(0, 0, "ok")), text="")
    yield case("write-crlf", read(), write("x\r\ny\r\n"))
    yield case("same-prefix", read(), write("hellX\nworld\n"))
    yield case("append-emoji", read(), apply(edit(3, 3, "y")), text="a👋b")
    yield case("emoji-follow", read(), apply(edit(3, 4, "中")), text="a👋b")
    yield case("surrogate-start", read(), apply(edit(2, 3, "bad")), text="a👋b")
    yield case("same-start", read(), apply(edit(0, 0, "!"), edit(0, 2, "Hi")))
    yield case("same-end", read(), apply(edit(0, 2, "Hi"), edit(2, 2, "!")))
    yield case("inside", read(), apply(edit(0, 4, "Hi"), edit(2, 2, "!")))
    yield case("identical-ranges", read(), apply(edit(0, 1, "A"), edit(0, 1, "B")))
    yield case("multiline", read(), apply(edit(2, 1, "-\n-", 0, 1)))
    yield case("mixed-success", read(), apply(edit(0, 1, "H"), edit(0, 1, "W", 1)))
    yield case("change-and-nop", read(), apply(edit(0, 1, "H"), edit(0, 1, "w", 1)))
    yield case("empty-insert", read(), apply(edit(0, 0, "")))
    yield case("inverted-lines", read(), apply(edit(0, 1, "x", 1, 0)))
    yield case("crlf-interior", read(), apply(edit(2, 2, "x")), text="a\r\nb")
    yield case("bad-coordinate", read(), apply(edit(-1, 1, "bad")))
    yield case("end-too-long", read(), apply(edit(5, 6, "x")))
    yield case("max-plus-one", read(), apply(*[edit(0, 0, str(i)) for i in range(129)]))
    yield case("write-nul", read(), write("a\0b"))
    yield case("stale-previous", read(), write("invalid", 2))
    yield case(
        "write-unknown",
        read(),
        dict(
            tool="write_file",
            arguments=dict(path="doc.md", content="ok", expected_revision=0, unknown=1),
        ),
    )
    yield case("conflict-apply", read(), dict(apply(edit(0, 1, "x")), external="new\n"))

    yield case("large-page", read(2147483648, 1))
    yield case("max-page", read(18446744073709551615, 1))
    for name, calls in [
        ("unchanged-then-edit", [read(), write("hello\nworld\n"), write("hello!")]),
        ("read-again", [read(), write("hi"), read()]),
        ("stale-after-save", [read(), write("hi"), read(), write("no", 0)]),
        ("edit-twice", [read(), write("hi"), read(), write("end", 1)]),
    ]:
        yield dict(case(name, *calls), sequence=True)


def original(profile, c):
    if not c.get("sequence"):
        return observe(profile, c)
    # Read one receipt and one saved image per step. A second edit may
    # advance the buffer again after the first receipt was issued.
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / ".red-agent-fixture").touch()
        (root / DOC).write_text(c["text"])
        proc = subprocess.run(
            [observer(profile)],
            input=encode(c["calls"]),
            cwd=root,
            env=environment(root),
            timeout=10,
            capture_output=True,
            check=True,
        )
        steps = json.loads(proc.stdout)
        results = []
        for step in steps:
            reply = step["reply"]
            if reply.get("error"):
                reply = dict(error=cause(reply["error"]))
            elif "path" in reply:
                assert reply["path"] == str(root / DOC)
                reply = {
                    k: reply[k]
                    for k in ("ok", "applied", "saved", "changed", "created", "revision")
                }
                reply["path"] = DOC
            assert step["text"] == step["disk"] and not step["dirty"]
            results.append(dict(reply=reply, disk=step["disk"], revision=step["revision"]))
        last = steps[-1]
        return dict(
            name=c["name"],
            steps=results,
            text=last["text"],
            revision=last["revision"],
            dirty=last["dirty"],
            disk=last["disk"],
        )


def main():
    fixed()
    receipt = "verified.json" if "--scored" in sys.argv else "public.json"
    info = json.loads((WORK / receipt).read_bytes())
    verify(info)
    cases = list(examples())
    refs = [[original(profile, c) for c in cases] for profile in PROFILES]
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
