"""Public review probes, kept separate from the original frozen scenarios."""

from cases import ESC, REDO, variations
from harness import VERTICAL, HORIZONTAL, FOCUS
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
