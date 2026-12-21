"""Stable visible document histories. Each action is (op, a, b, c, d, text)."""

import random

LIMIT = 2 * 1024 * 1024
MAX = 2**32 - 1
LINE = "aé漢👋e\u0301" + "x" * 49 + "\r\n"


def op(code, a=0, b=0, c=0, d=0, text=""):
    return code, a, b, c, d, text


def reset(text="", kind=0, revision=0):
    return op(0, kind, revision & MAX, revision >> 32, text=text)


def edit(start, end, text=""):
    return op(1, start, end, text=text)


def seeded(seed, count):
    rng = random.Random(seed)
    units = [
        "a",
        "β",
        "x",
        "漢",
        "e\u0301",
        "🦉",
        "\r",
        "\n",
        "\r\n",
        "\t",
        "🇧🇷",
        "\u2028",
        "\f",
        "\0",
        "\v",
        "\x85",
        "\u2029",
        "👨‍👩‍👧‍👦",
        " ",
        "\u200d",
    ]
    value = "".join(rng.choices(units, k=24))
    steps = [reset(value, seed % 2)]
    for _ in range(count):
        action = rng.randrange(14)
        if action < 8:
            a = rng.randrange(len(value) + 1)
            b = min(len(value), a + rng.randrange(0, 9)) if action > 2 else a
            inserted = "".join(rng.choices(units, k=rng.randrange(5))) if action != 5 else ""
            steps.append(edit(a, b, inserted))
            value = value[:a] + inserted + value[b:]
        elif action == 8:
            steps.append(op(3))
        elif action == 9:
            steps.append(edit(len(value) + 1, len(value) + 1, "overflow"))
        else:
            steps.append(op(rng.choice([4, 5, 6]), rng.randrange(8)))
        steps.append(op(7, rng.randrange(9), rng.choice([0, 1, 3, 5, 20, MAX])))
        steps.append(op(8, rng.randrange(len(value.encode()) + 2)))
    return steps + [op(5, i) for i in range(8)] + [op(9)]


def visible():
    yield "D01-empty", [
        reset(),
        edit(0, 0),
        op(7),
        op(8),
        edit(0, 0, "📄"),
        op(8, 3),
        op(8, 4),
        op(8, 5),
        edit(0, 1),
        op(3),
        op(3),
        reset("", 2),
        op(9),
    ]
    yield "D02-restore", [
        reset("alpha"),
        edit(1, 2, "l"),
        edit(1, 3, "LP"),
        edit(1, 3, "lp"),
        op(3),
        edit(0, 5),
        edit(0, 0, "alpha"),
        op(3),
    ]
    yield "D03-unknown", [
        reset("🙃a", 1),
        edit(0, 1, "🙃"),
        edit(1, 2),
        edit(1, 1, "a"),
        op(3),
        edit(0, 1, "👋"),
        edit(0, 1, "🙃"),
        reset("", 1),
        op(3),
    ]
    yield "D04-wrap", [
        reset("x", 0, 2**64 - 2),
        op(4, 0),
        edit(0, 0, "y"),
        edit(0, 1),
        op(3),
        op(5),
        edit(1, 1, "B"),
        op(7, 0, MAX),
    ]
    yield "D05-snapshot", [
        reset("old"),
        op(4, 3),
        edit(0, 3, "new"),
        op(3),
        op(4, 2),
        op(5, 3),
        edit(0, 3, "old"),
        op(5, 2),
        op(4, 3),
        op(5, 3),
        op(6, 2),
        op(5, 2),
        op(6, 2),
        reset("newer"),
        op(5, 3),
    ]
    yield "D06-pairs", [
        reset("a\rb\nc"),
        edit(2, 3),
        op(7, 0, 99),
        op(8, 2),
        op(4, 1),
        edit(2, 2, "!"),
        op(8, 2),
        op(7, 1, 99),
        op(5, 1),
        edit(2, 3),
        edit(1, 2),
        edit(1, 1, "\r"),
        edit(2, 3),
        op(7, 1, 2),
        op(8, 2),
    ]
    yield "D07-clamp", [
        reset("a👋\r\nb\n"),
        op(2, 0, 99, 1, 0, "/"),
        op(7, 0, 2),
        op(2, MAX, MAX, MAX, MAX, "fin"),
        op(2, 1, 2, 0, 1, "bad"),
        op(2, 0, 0, MAX, MAX, ""),
    ]
    yield "D08-invalid", [
        reset("old"),
        op(4),
        edit(3, 1, "bad"),
        edit(0, 4),
        edit(4, 4, "x"),
        edit(MAX, MAX, "x"),
        op(8, MAX),
        op(7, MAX, MAX),
        op(5),
        op(9),
    ]
    value = "θ\r\n👍🏿\na\vb\fc\u0085d\u2028e\u2029f\r🇧🇷\0e\u0301"
    yield "D09-lines", [reset(value)] + [op(8, i) for i in range(len(value.encode()) + 2)] + [
        op(7, line, col) for line in range(12) for col in (0, 1, 2, MAX)
    ] + [op(2, 1, 0, 5, MAX, "z\r\n漢"), op(7, 1, MAX), op(8, 12)]
    for offset in (255, 1023, 2047, 4095, 8191, 16383):
        text = "x" * offset + "\r\n🚀\u0301汉\n" + "🙂" * 513
        yield f"D10-seam-{offset}", [
            reset(text),
            op(4),
            op(7, 0, MAX),
            op(8, offset + 1),
            edit(offset + 1, offset + 1, "α"),
            op(7, 1, 1),
            edit(offset + 1, offset + 2),
            op(5),
            op(7, 1, 1),
            op(8, offset + 3),
            edit(offset, offset + 2, "\n"),
            op(8, offset + 2),
            op(9),
        ]
    yield "D11-long-line", [
        reset("A" * 32000 + "🦉" * 8192 + "b" * 32768),
        op(4),
        edit(32002, 32005, "漢\r\n"),
        op(7, 1, 1024),
        op(8, 32012),
        op(5),
        op(3),
        edit(0, 10000, "\0"),
        op(8, 50000),
        op(9),
    ]
    yield "D12-megabyte", [
        reset(LINE * 16384),
        op(4),
        edit(1, 2, "e"),
        op(7, 0, 4),
        op(7, 12300, 8),
        op(2, 8192, 1, 8193, 2, "\r👋\n"),
        op(4, 7),
        op(7, 8193, 1),
        op(8, 524291),
        op(3),
        edit(0, 125000),
        op(7, 3, MAX),
        op(5, 7),
        op(5),
        op(6, 7),
        op(9),
    ]
    yield "D13-capacity", [
        reset("q" * LIMIT),
        op(4),
        edit(LIMIT, LIMIT, "!"),
        edit(0, 1, "🦉"),
        edit(0, 4, "🦉"),
        op(8, LIMIT - 1),
        op(5),
        op(9),
    ]
    yield "D14-slots", [reset("start")] + [
        s for i in range(8) for s in [edit(0, 0, "🍊"), op(4, i), op(3)]
    ] + [op(5, i) for i in reversed(range(8))] + [op(6, i) for i in range(8)]
    for i in range(20):
        yield f"R{i:02}", seeded(81293 + i, 48)
    for i in range(5):
        yield f"C{i:02}", canonical(443 + i)


def canonical(seed):
    rng = random.Random(seed)
    steps = [reset("e\u0301\n🚀\r\n\t漢\x85🙂\r")]
    for i in range(40):
        start = rng.randrange(4)
        end = start + rng.randrange(2)
        steps.append(
            op(
                2,
                start,
                rng.choice([0, 1, 2, 20]),
                end,
                rng.choice([0, 2, 3, MAX]),
                rng.choice(["", "\r", "\n", "\r\n", "👋\n\r\n", "漢\u2028A", "a\0b", "\u0301"]),
            )
        )
        steps.append(op(7, rng.randrange(6), rng.randrange(9)))
        steps.append(op(8, rng.randrange(22)))
        if i % 5 == 0:
            steps.append(op(4, i // 5))
        if i % 7 == 0:
            steps.append(op(3))
    return steps + [op(5, n) for n in range(8)]


def workload():
    steps = [reset(LINE * 16384), op(4, 0)]
    for i in range(120):
        line = (3 + i * 7919) % 16384
        pos = line * len(LINE) + 18
        steps.extend((edit(pos, pos + 1, "Q"), op(7, line, 20)))
        if i in (2, 8, 14):
            steps.append(op(4, 1 + (i - 2) // 6))
    steps.extend([op(5, i) for i in range(4)] + [op(9)])
    return steps
