"""Public document workflows and generated variants for the coordinator."""

import random
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "reference/src/plugin/lua/templates/edit.lua"
PROBE = """local red=require("red")
red.command{name="Inspect",run=function(ctx)
    local s,e=ctx.documents.snapshot()
    if not s then return nil,e end
    ctx.ui.message("revision "..s.document.revision)
end}
"""


def case(name, text, source, commands=("Run",)):
    return dict(name=name, text=text, source=source, commands=list(commands))


def script(body):
    return """local red=require("red")
red.command{name="Run",run=function(ctx)
    local function report(message)
        ctx.ui.message(message)
        return message
    end
    local snapshot,err=ctx.documents.snapshot()
    if not snapshot then return report(err.message) end
    local d=snapshot.document
""" + body + "\nend}\n"


def change(start, end, text, expected=None):
    def pos(i):
        y, x = (0, i) if isinstance(i, int) else i
        return "{line=%d,character=%d}" % (y, x)

    def quote(s):
        return json.dumps(s, ensure_ascii=False)

    pre = "" if expected is None else ",expected_text=" + quote(expected)
    return (
        "{range={start=" + pos(start) + ',["end"]=' + pos(end) + "},text=" + quote(text) + pre + "}"
    )


def apply(edits, revision="d.revision", after=None):
    return script(
        """
    local result,err=ctx.documents.apply{
        path=d.path, expected_revision="""
        + revision
        + """, label="Test edit",
        edits={"""
        + ",".join(edits)
        + """}
    }
    if not result then return report(err.message) end
    """
        + (after or 'return report("applied "..result.revision)')
    )


def undo(extra=""):
    return (
        """
    """
        + extra
        + """
    local back,err=ctx.documents.undo{path=d.path,transaction_id=result.transaction_id}
    if not back then return report(err.message) end
    return report("undone "..back.revision)
    """
    )


def public():
    source = TEMPLATE.read_text()
    yield case("original", "雪\n", source, ["MarkDocument"])
    yield case("original-undo", "雪\n", source, ["MarkDocument", "UnmarkDocument"])
    yield case(
        "snapshot", "hi👋", script('return report(d.buffer_index.." "..d.revision.." "..d.text)')
    )
    text = "a👋b\n"
    mark = change(1, 2, "雪", "👋")
    yield case("scalar", text, apply([mark]))
    yield case("combining", "e\u0301!", apply([change(1, 2, "", "\u0301")]))
    yield case("crlf", "one\r\ntwo\r\n", apply([change((0, 3), (1, 0), " ", "\r\n")]))
    yield case("eof", "one\n", apply([change((1, 0), (1, 0), "more")]))
    yield case("reverse-order", text, apply([change(2, 3, "c"), change(0, 1, "A")]))
    yield case("same-position", text, apply([change(1, 1, "x"), change(1, 1, "y")]))
    yield case("batch-undo", text, apply([change(0, 1, "X"), mark], after=undo()))
    yield case("stale", text, apply([mark], "d.revision+1"))
    yield case("preimage", text, apply([change(0, 1, "zz"), change(1, 2, "x", "oops")]))
    yield case("overlap", text, apply([change(0, 2, "A"), mark]))
    yield case("reversed", text, apply([change(2, 1, "A")]))
    yield case("column", text, apply([change(1, 4, "x")]))
    yield case("line", text, apply([change((2, 0), (2, 0), "x")]))
    yield case("empty", text, apply([]).replace("edits={}", "edits=red.array()"))
    yield case("no-change", text, apply([change(1, 2, "👋")]))
    yield case("wrong-id", text, apply([mark], after=undo('result.transaction_id="never"')))
    yield case(
        "empty-history",
        text,
        script('local _,e=ctx.documents.undo{transaction_id="none"}; return report(e.message)'),
    )
    yield case(
        "superseded",
        text,
        apply(
            [mark],
            after=undo(
                "ctx.documents.apply{expected_revision=result.revision,edits={"
                + change(0, 0, "x")
                + "}}"
            ),
        ),
    )


def variants(seed):
    rng = random.Random(seed)
    for n in range(20):
        word = "".join(rng.choice("aえλ👋bégß") for _ in range(7))
        i = rng.randrange(1, 6)
        put = change(i, i + 1, "X" + str(n), word[i])
        edits = [
            apply([put]),
            apply([put, change(0, 1, "Z")], after=undo()),
            apply([change(i, i + 1, "wrong", "no")]),
            apply([put, change(i - 1, i + 1, "B")]),
            apply([change(i, i, "!"), put]),
        ]
        yield case(f"variant-{n}", word + rng.choice(["", "\n", "\r\n"]), edits[n % len(edits)])
