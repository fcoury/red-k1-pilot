"""Visible cases and the fixed repeated-lookup workload. Offsets are zero-based."""

import random


def offsets(text):
    n = len(text.encode())
    if n < 80:
        return [*range(n + 2), 1000000, 0, n // 2]
    return [
        0,
        1,
        2,
        3,
        4,
        5,
        7,
        8,
        12,
        14,
        15,
        16,
        17,
        31,
        63,
        254,
        255,
        256,
        1023,
        1024,
        1025,
        n // 2,
        n - 2,
        n - 1,
        n,
        n + 1,
        1000000,
    ]


def raw_cases(label, text):
    ns = offsets(text)
    yield label + "-raw", 1, text, ns
    lines = sorted(
        {0, 1, 2, 3, text.count("\n"), len(text.splitlines()), len(text.splitlines()) + 1, 99999}
    )
    yield label + "-doc", 2, text, [v for line in lines for n in ns for v in (line, n)]


def display_cases(label, text):
    ns = offsets(text)
    for tab, intervals in [(0, []), (4, []), (8, [0, 2, 5, 1]), (1, [3, 0, 7])]:
        yield f"{label}-tabs-{tab}", 3, text, [tab, len(intervals), *intervals, *ns]
    for mode in [0, 1]:
        for width in [0, 1, 2, 3, 5, 8, 13, 24]:
            hits = [
                v
                for row in range(0, len(text) + 2)
                for col in [0, 1, 2, width // 2, width, width + 2]
                for v in (row, col)
            ]
            yield f"{label}-layout-{mode}-{width}", 4, text, [
                mode,
                width,
                [0, 1, 2, 4, 8][width % 5],
                *hits,
            ]


def visible():
    for label, text in [
        ("empty", ""),
        ("ascii", "Red"),
        ("crlf", "a\r\nb\r\n"),
        ("cr", "\rA\rB\r"),
        ("lf", "\n\na\n"),
        ("mixed", "a\r\nβ\n👋\rZ"),
        ("controls", "\x00\t\x1b\x7f\x85"),
        ("breaks", "a\vb\fc\x85d\u2028e\u2029f"),
        ("accent", "cafe\u0301 café"),
        ("emoji", "a👋🏽b"),
        ("zwj", "👩‍💻太郎"),
        ("flags", "🇧🇷🇨🇦🇽"),
        ("indic", "क्‍ष"),
        ("arabic", "أهلا لا"),
        ("hangul", "각"),
        ("zero", "\u0301\u200bA\u200d\ufeff"),
        ("extremes", "\u007f\u0080\u07ff\u0800\ud7ff\ue000\uffff\U00010000\U0010ffff"),
        ("tabs", "\t漢字\t👨‍👩‍👧‍👧  x\t"),
        ("full", "abcd efgh \nxyz"),
        ("spaces", "  abc     def   "),
        ("nbsp", "a\u00a0b\u202fc d"),
        ("elision", "A   \tBeeee C"),
        ("words", "hello 世界! abc-xyz\nend"),
        ("quotes", "‘Hello’—(wide)  猫."),
        ("exact", "ab\nab\r\nabcd"),
    ]:
        yield from raw_cases(label, text)
        yield from display_cases(label, text)
    yield from raw_cases("rope-join", "x" * 1023 + "🚀\r\n" + "界e\u0301" * 400)
    yield from raw_cases("long", "aé漢👋e\u0301\t" * 256)
    yield "time-control", 5, "a👋", [0, 1, 2, 3, 4, 5, 6] * 16


def reserved(seed):
    rng = random.Random(seed)
    units = [
        "π",
        "A",
        "🌱",
        "👩🏽‍🚀",
        "\u0301",
        "文",
        " ",
        "\n",
        "\r",
        "\r\n",
        "\u200d",
        "🇧🇷",
        "\0",
        "\t",
        "\u200b",
        "\u2028",
        "ع",
        "\u00a0",
        "\x85",
        "-",
        "\ufe0f",
        "가",
        "1️⃣",
    ]
    for i in range(24):
        text = "".join(rng.choices(units, k=rng.randint(3, 23)))
        label = f"H{i+1:02}"
        yield from raw_cases(label, text)
        stops = [rng.randrange(9) for _ in range(rng.randrange(7))]
        yield label + "-columns", 3, text, [rng.randrange(10), len(stops), *stops, *offsets(text)]
        for mode in (0, 1):
            hits = [v for _ in range(30) for v in (rng.randrange(15), rng.randrange(25))]
            yield f"{label}-layout-{mode}", 4, text, [
                mode,
                rng.randrange(15),
                rng.randrange(9),
                *hits,
            ]


def workload():
    text = "aé漢👋e\u0301\t" * 256
    args = [(i * 1013 + 17) % (len(text.encode()) + 64) for i in range(256)]
    return ("long-line", 5, text, args)
