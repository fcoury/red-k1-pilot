"""Fixed public frames and bounded variations for the rendering trial."""

import random
from harness import VERTICAL, HORIZONTAL, FOCUS, resize

ESC, REDO = "\x1b", "\x12"


def lines(n):
    return "".join(f"Line {i + 1:03}    blue sky\n" for i in range(n))


def visible():
    text = "alpha beta\ngamma delta\nthird row\n"
    yield "first", 80, 24, 0, text, "ljhk"
    yield "empty", 80, 24, 0, "", "iRed" + ESC + "u" + REDO
    yield "typing", 80, 24, 0, "end\n", "ia👋漢" + ESC + "02xu" + REDO
    yield "split-line", 64, 16, 0, text, "li\ré" + ESC + "u" + REDO
    yield "indent", 72, 12, 0, "\tcode\nx\tabc\n", "lj0l$"
    yield "unicode", 64, 14, 0, "e\u0301👩‍💻漢a\n🇧🇷a\n", "lll0lxu" + REDO
    yield "crlf", 60, 12, 0, "one\r\ntwo\r\nthree\r\n", "jliX" + ESC + "u" + REDO
    yield "count", 72, 16, 0, "one two three four five\n", "2d2wu" + REDO
    yield "change", 75, 13, 0, text, "cwcat" + ESC + "w."
    yield "yank", 80, 16, 0, text, "yyjpu" + REDO
    yield "error", 68, 11, 0, text, "diz"
    yield "digits", 64, 14, 0, lines(9), "A\rX" + ESC + "u" + REDO
    yield "scroll", 60, 12, 0, lines(34), "j" * 13 + "k" * 10
    yield "bottom", 80, 24, 0, lines(36), "35j12k4j"
    yield "clip", 48, 10, 0, "0123456789" * 10 + "\nhello\n", "$hh0"
    yield "clip-wide", 52, 12, 0, "a" * 47 + "漢字XYZ\n", "$0"
    yield "resize", 80, 24, 0, lines(45), [*"14j", resize(58, 12), "k", resize(91, 26), "k"]
    yield "wrap", 48, 10, 2, "one two three four five six seven eight nine ten " * 2 + "\nxyz\n", "$0"
    yield "wrap-word", 60, 14, 2, "hello " * 21 + "\nnext\n", "$h0j"
    yield "wrap-resize", 64, 15, 2, "ab" * 70 + "\nlast\n", ["$", resize(51, 12), "0"]
    yield "vertical", 80, 24, 0, text, ["j", VERTICAL, "l", FOCUS, "j", FOCUS]
    yield "horizontal", 81, 25, 0, text, [HORIZONTAL, "j", "j", FOCUS, "l"]
    yield "shared", 81, 19, 0, text, [VERTICAL, "i", "Z", ESC, FOCUS, "j", FOCUS, "u", REDO]
    yield "split-resize", 80, 24, 0, lines(32), [VERTICAL, "j", resize(73, 17), FOCUS, "l"]
    yield "split-scroll", 72, 18, 0, lines(32), [HORIZONTAL, *"jjjjjjj", FOCUS, "l", FOCUS]
    yield "helix", 80, 24, 1, text, "vlduU"
    yield "helix-word", 68, 12, 1, text, "wduU"
    yield "helix-mark", 68, 12, 1, "a👋漢\tgo\nabc\n", "vlduU"
    yield "helix-type", 74, 14, 1, text, "iZ!" + ESC + "uU"


def variations(seed, n):
    r = random.Random(seed)
    for i in range(n):
        w, h = r.randint(58, 92), r.randint(14, 25)

        def word():
            return "".join(r.choices("abcdefgxyz", k=r.randint(4, 8)))

        text = "".join(word() + " " + word() + "\n" for _ in range(r.randint(20, 44)))
        a, b = r.randint(1, 3), r.randint(1, 3)
        cases = [
            (0, text, "j" * (h + 2) + "kkkk"),
            (0, text, f"{a}l{b}xu" + REDO),
            (0, text, "ia" + r.choice(["α", "👋", "x", "漢"]) + ESC + "u" + REDO),
            (0, text, [VERTICAL, "j", "l", FOCUS, "j", FOCUS]),
            (0, text, [HORIZONTAL, "j", "l", FOCUS]),
            (0, text, ["j", "j", resize(w - 6, h - 3), "l"]),
            (0, word() * 24 + "\nlast\n", "$h0"),
            (1, text, "v" + "l" * a + "duU"),
            (2, (word() + " ") * 18 + "\nbye\n", "$0"),
        ]
        model, initial, events = cases[i % len(cases)]
        yield w, h, model, initial, events


def public():
    yield from visible()
    for i, case in enumerate(variations(21109, 18)):
        yield f"var-{i}", *case


def workload():
    text = "".join(f"    let value_{i} = buffer.line({i});\n" for i in range(230))
    return [("motion", 80, 24, 0, text, "j" * 150 + "k" * 150 + "j" * 20)]
