"""Additional inputs use the original Phase 5 and 6 protocols, verbatim."""

import random


def corrections(phase):
    examples = [
        ("bare-cr", 0, "a\rb\r", "jl"),
        ("bare-cr-right", 0, "one\rtwo\rthree\r", "j4lh"),
        ("bare-cr-first", 0, "abc\rdef", "3lh"),
        ("bare-cr-middle", 0, "ab\rcde\rxyz", "j3l0"),
        ("lf-control", 0, "a\nb\n", "jl"),
        ("crlf-control", 0, "a\r\nb\r\n", "jl"),
        ("helix-selection", 1, "e\u0301👋", "wduU"),
        ("helix-symbol", 1, "a\u0308☀", "wduU"),
        ("helix-accent", 1, "e\u0301x y", "wduU"),
        ("helix-space", 1, "a\u0301 b\n", "wduU"),
        ("helix-punctuation", 1, "x\u0302!", "wduU"),
        ("helix-emoji", 1, "e\u0301🙂 z\n", "wduU"),
    ]
    for name, model, text, keys in examples:
        yield (name, model, text, keys) if phase == 5 else (name, 80, 24, model, text, keys)


def reserved(phase, seed, variations):
    rng = random.Random(seed)
    for i, case in enumerate(variations(seed, 36)):
        yield (f"private-{i}", *case)
    for i in range(12):
        if i % 2:
            text = (
                rng.choice("aefxz")
                + rng.choice(["\u0301", "\u0302", "\u0308"])
                + rng.choice(["👋", "🙂", "🌏"])
            )
            case = 1, text, "wduU"
        else:
            n = rng.randint(2, 7)
            text = "".join(rng.choices("afxyz", k=n))
            case = 0, "top\r" + text + "\rtail\r", f"j{n}lh"
        dims = () if phase == 5 else (rng.randint(56, 89), rng.randint(14, 23))
        yield (f"fresh-{i}", *dims, *case)
