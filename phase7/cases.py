"""Bounded journeys through actual terminals. Only disposable UTF-8 fixtures."""

import random

DEFAULT = "wrap = false"
ONE = {"a.txt": "abc\n"}
TWO = {**ONE, "b.txt": "def\n"}


def case(name, steps, files=ONE, args=("a.txt",), settings=DEFAULT):
    return dict(name=name, steps=steps, files=files, args=args, settings=settings)


def public():
    yield case("read", [":q"])
    yield case("create", ["iHello<Esc>", ":wq"], {}, ["new.txt"])
    yield case("scratch", ["iTest<Esc>", ":w out.txt", ":q"], {}, [])
    yield case("empty", ["iTwo<Esc>", ":wq"], {"a.txt": ""})
    yield case("append", ["A!<Esc>", ":wq"], {"a.txt": "abc"})
    yield case("crlf", ["iZ<Esc>", ":wq"], {"a.txt": "one\r\ntwo\r\n"})
    yield case("unicode", ["i漢👋<Esc>", ":wq"], {"a.txt": "café\n"})
    yield case("undo", ["iXYZ<Esc>", "u", "<Redo>", ":wq"])
    yield case("dirty", ["iX<Esc>", ":q", ":w", ":q"])
    yield case("discard", ["iX<Esc>", ":q!"])
    yield case("save-as", ["iX<Esc>", ":w copy.txt", ":q"])
    yield case("overwrite", ["iX<Esc>", ":w b.txt", ":w! b.txt", ":q!"], TWO)
    yield case("conflict", ["iX<Esc>", "<Replace>", ":w", ":w!", ":q!"])
    yield case("reload", ["iX<Esc>", ":e!", ":q!"])
    yield case(
        "second", ["iX<Esc>", ":bn", "A!<Esc>", ":w", ":bp", "u", ":qa!"], TWO, ["a.txt", "b.txt"]
    )
    yield case("edit", [":e b.txt", "iT<Esc>", ":wq"], TWO)
    yield case("split", [":vsplit b.txt", "iX<Esc>", ":w", ":qa!"], TWO)
    yield case("shared", [":split", "iZ<Esc>", ":w", ":qa!"])
    yield case("helix", ["iX<Esc>", ":wq"], settings='editing_model = "helix"')
    yield case(
        "scroll", ["12j", "k", ":q"], {"a.txt": "".join(f"Line {i:02}\n" for i in range(40))}
    )
    yield case("tabs", ["j", "k", ":q"], {"a.txt": "\talpha\nbeta\n"}, settings="tabstop = 8")
    yield case("wrap", ["$", "0", ":q"], {"a.txt": "abc " * 25 + "\nend\n"}, settings="wrap = true")
    yield case("paste", ["i<Paste><Esc>", ":wq"])
    yield case("spaces", ["iA<Esc>", ":wq"], {"two words.txt": "hi\n"}, ["two words.txt"])


def variations(seed, n):
    gen = random.Random(seed)
    for i in range(n):
        word = "".join(gen.choices("abcxyz", k=gen.randint(3, 9)))
        add = "".join(gen.choices("AKα漢", k=gen.randint(1, 4)))
        files = {"a.txt": word + gen.choice(["", "\r\n", "\n"])}
        keys = gen.choice(["A", "i"]) + add + "<Esc>"
        steps = [
            [keys, ":wq"],
            [keys, ":q!"],
            [keys, "u", "<Redo>", ":wq"],
            [keys, ":w copy.txt", ":q"],
        ][i % 4]
        yield case(f"generated-{i}", steps, files)
