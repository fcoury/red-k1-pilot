"""Editor tool calls shared by the original Rust dispatcher and a local provider."""

import random

DOC = "doc.md"


def call(tool, **values):
    return dict(tool=tool, arguments=dict(path=DOC, **values))


def read(start=1, count=400):
    return call("read_file", start_line=start, line_count=count)


def write(text, revision=0):
    return call("write_file", expected_revision=revision, content=text)


def edit(a, b, text, row=0, end_row=None):
    start = dict(line=row, character=a)
    end = dict(line=row if end_row is None else end_row, character=b)
    return dict(start=start, end=end, new_text=text)


def apply(*edits, revision=0):
    return call("apply_edits", expected_revision=revision, edits=list(edits))


def case(name, *steps, text="hello\nworld\n"):
    return dict(name=name, text=text, calls=list(steps))


def public():
    yield case("read", read())
    yield case("one-line", read(1, 1))
    yield case("last", read(2, 1))
    yield case("beyond", read(20, 4))
    yield case("without-lf", read(2, 2), text="head\ntail")
    yield case("crlf-page", read(2, 1), text="a\r\nb\r\nc\r\n")
    yield case("empty-line", read(1, 1), text="\nend")
    yield case("empty-file", read(), text="")
    yield case("page-again", read(1, 1), read(2, 1))
    yield case("unicode", read(), text="雪👋 é\n")
    yield case("write", read(), write("replacement\n"))
    yield case("remove-everything", read(), write(""))
    yield case("unchanged-write", read(), write("hello\nworld\n"))
    yield case("no-final-lf", read(), write("plain"))
    yield case("save-unicode", read(), write("β雪👋\n"))
    yield case("write-stale", read(), write("forbidden\n", 99))
    yield case("edit-stale", read(), apply(edit(0, 1, "X"), revision=9))
    yield case("edit-start", read(), apply(edit(0, 0, "> ")))
    yield case("edit-end", read(), apply(edit(5, 5, "!", 1)))
    yield case("erase", read(), apply(edit(0, 5, "")))
    yield case("no-change", read(), apply(edit(1, 3, "el")))
    yield case("two-lines", read(), apply(edit(1, 2, "...", 0, 1)))
    yield case("reverse-order", read(), apply(edit(0, 5, "B", 1), edit(0, 5, "A")))
    yield case("adjacent", read(), apply(edit(0, 2, "A"), edit(2, 5, "B")))
    yield case("emoji", read(), apply(edit(1, 3, "wave")), text="a👋b\n")
    yield case("combining", read(), apply(edit(2, 3, "!")), text="aéc\n")
    yield case("crlf", read(), apply(edit(1, 0, " ", 0, 1)), text="a\r\nb\r\n")
    yield case("split-surrogate", read(), apply(edit(1, 2, "x")), text="a👋b\n")
    yield case("backwards", read(), apply(edit(3, 2, "x")))
    yield case("outside-line", read(), apply(edit(0, 9, "x")))
    yield case("missing-line", read(), apply(edit(0, 0, "x", 8)))
    yield case("overlap", read(), apply(edit(0, 3, "a"), edit(2, 5, "b")))
    yield case("two-inserts", read(), apply(edit(1, 1, "a"), edit(1, 1, "b")))
    yield case("empty-batch", read(), apply())
    yield case("invalid-last", read(), apply(edit(0, 1, "a"), edit(2, 8, "b", 1)))
    yield case("nul", read(), apply(edit(0, 0, "\0")))
    yield case("extra-field", read(), apply(dict(edit(0, 0, "x"), extra=True)))
    yield case("external-change", read(), dict(write("agent\n"), external="outside\n"))


def variants(seed):
    rng = random.Random(seed)
    for i in range(6):
        tag = str(rng.randint(1000, 9999))
        prefix = rng.choice(["晴", "é", "🦋", "🚀β"])
        n = len(prefix.encode("utf-16-le")) // 2
        doc = prefix + "abcd\n" + tag + "\n"
        yield case(f"page-{i}", read(rng.choice([1, 2]), 1), text=doc)
        yield case(f"unicode-{i}", read(), apply(edit(n, n + 2, tag)), text=doc)
        yield case(f"whole-{i}", read(), write(tag + " " + prefix + "\n"), text=doc)
        yield case(f"invalid-{i}", read(), apply(edit(n, n + 8, tag)), text=doc)
