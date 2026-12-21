"""Public review probes, kept separate from the original frozen scenarios."""

from cases import ESC, REDO, variations
from harness import VERTICAL, HORIZONTAL, FOCUS, resize
from show import notebook


def review():
    for i, case in enumerate(variations(4817905, 54)):
        yield f"varied-{i}", *case

    for w, h in ((48, 10), (67, 13), (127, 36), (240, 100)):
        for name, model, events in [
            ("type", 0, "jki👋漢" + ESC + "u" + REDO),
            ("select", 1, "vlduU"),
            ("right", 0, ["j", VERTICAL, "l", FOCUS, "j", FOCUS]),
            ("below", 0, [HORIZONTAL, "j", "j", FOCUS]),
        ]:
            yield f"practice-{name}-{w}", w, h, model, notebook(model), events

    yield "max-text", 80, 24, 0, "a" * 65536, "$0"
    yield "many-lines", 50, 10, 0, "a\n" * 1000, "999j"
    yield "tall-wrap", 48, 10, 2, "ab" * 240 + "\nlast\n", "$0"
    yield "pair", 80, 12, 0, "    (text)\n", "lllll"
    yield "two-views", 80, 20, 0, "this\nthat\n", [VERTICAL, "j", "i", "🌏", ESC, FOCUS, "j", FOCUS]

    for i, (text, before, other) in enumerate(
        [
            ("ab", "", ""),
            ("abc", "l", ""),
            ("abcd", "ll", "l"),
            ("abc", "", "l"),
            ("e\u0301xy", "l", ""),
            ("abcd\nrest", "l", ""),
            ("一二三", "l", "l"),
        ]
    ):
        for j, history in enumerate(["", "u", "u" + REDO]):
            yield f"split-break-{i}-{j}", 48, 10, 0, text, [
                *before,
                VERTICAL,
                *other,
                "i",
                "\r",
                ESC,
                *history,
                FOCUS,
            ]
    for n, prior in enumerate(["j", ""]):
        yield f"goal-{n}", 48, 10, 0, "ab\nx\nab", [*"lj", VERTICAL, *prior, *"aX", ESC, FOCUS, "j"]
    yield "helix-zwj", 48, 10, 1, "👩‍💻a", "l"
    yield "wrap-resize-plus-one", 48, 10, 2, "a" * 353, ["$", resize(49, 10)]
    yield "wrap-partial", 48, 10, 2, "z\n" + "a" * 309, "$j"
    yield "split-resize", 48, 10, 0, "a\n" * 5, [HORIZONTAL, "j", resize(49, 10)]
    yield "split-edit", 48, 10, 0, "a\n" * 5, [HORIZONTAL, "j", "x"]
    yield "split-reverse", 48, 10, 0, "a\n" * 5, [HORIZONTAL, *"jjk"]
    yield "split-focus", 48, 10, 0, "a\n" * 6, [HORIZONTAL, *"2j", FOCUS, *"dd", FOCUS]
    yield "split-enter", 48, 10, 0, "a\n" * 4, [HORIZONTAL, "i", "\r", ESC]
    long_text = "".join(f"a{i}bcde\n" for i in range(22))
    yield "lower", 60, 12, 0, long_text, [*"5j", HORIZONTAL, FOCUS]
    yield "middle-line", 60, 12, 0, "abcde\n", [*"ll", VERTICAL, "l", "i", "\r", ESC, FOCUS]
    yield "past", 60, 12, 0, "abcde\n", [*"iX", ESC, VERTICAL, "u", FOCUS]
    yield "jump", 60, 12, 0, long_text, [VERTICAL, *"6j", FOCUS, resize(60, 10), FOCUS]
    yield "sticky", 60, 12, 0, "abcde\n", ["$", VERTICAL, "x", FOCUS]
    yield "move", 48, 10, 0, "ab", [VERTICAL, "i", "X", ESC, "u", FOCUS]
