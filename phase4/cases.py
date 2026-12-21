"""Visible histories plus deterministic action generation for the trial."""

import random

LIMIT = 512 * 1024
MAX = 2**32 - 1


def op(code, a=0, b=0, c=0, d=0, text=""):
    return code, a, b, c, d, text


def reset(text="", cap=32, revision=0):
    return op(0, cap, revision & MAX, revision >> 32, text=text)


def begin(label=1, x=0, y=0, top=0):
    return op(1, x, y, top, label)


def edit(start, end, text=""):
    return op(2, start, end, text=text)


def commit(x=0, y=0, top=0):
    return op(3, x, y, top)


def mark(slot, offset, right=1):
    return op(10, slot, offset, right)


def change(start, end, text, label=1):
    return [begin(label, start), edit(start, end, text), commit(start + len(text))]


def seeded(seed):
    rng = random.Random(seed)
    letters = ["a", "ζ", "🥝", "\r", "\n", "\r\n", "\0", "👨‍👩‍👧", "漢", "e\u0301", "\x85", " "]
    steps = [reset("a\r\nβ🥑\nend", rng.randint(2, 15)), mark(0, 1), mark(1, 1, 0)]
    for i in range(55):
        if rng.randrange(10) < 5:
            steps.append(begin(i + 1, rng.randrange(6), rng.randrange(5), rng.randrange(3)))
            for _ in range(rng.randrange(5)):
                n = rng.randrange(5)
                steps.append(
                    edit(n, n + rng.randrange(3), "".join(rng.choices(letters, k=rng.randrange(4))))
                )
                if rng.randrange(6) == 0:
                    steps.append(op(rng.choice([8, 11, 16])))
            steps.append(commit(rng.randrange(5), rng.randrange(5), rng.randrange(3)))
        else:
            steps.append(
                rng.choice(
                    [
                        op(4),
                        op(4),
                        op(5),
                        op(6),
                        op(7),
                        op(8),
                        op(9, rng.randrange(10)),
                        op(11),
                        op(12),
                        op(15),
                        mark(rng.randrange(4), rng.randrange(7), rng.randrange(2)),
                    ]
                )
            )
    return steps + [op(4)] * 12 + [op(5)] * 12 + [op(12), op(14)]


def visible():
    yield "T01-empty", [
        reset(),
        op(4),
        op(5),
        op(6),
        op(7),
        op(16),
        op(12),
        op(15),
        edit(0, 0, "x"),
        begin(),
        commit(3),
        commit(),
        begin(),
        op(16),
        op(14),
    ]
    yield "T02-insert", [
        reset("end\n"),
        mark(0, 0),
        mark(1, 0, 0),
        begin(3),
        edit(0, 0, "a"),
        edit(1, 1, "👋"),
        edit(2, 2, "e\u0301"),
        commit(3),
        op(4),
        op(5),
        op(4),
        op(4),
        op(5),
        op(5),
    ]
    yield "T03-multi", [
        reset("abc\ndef\n"),
        begin(7, 2, 1, 1),
        edit(1, 3, "漢字"),
        begin(8, 5, 0, 0),
        edit(4, 7, "z"),
        edit(0, 0, "X"),
        commit(2, 1, 0),
        op(13, 0, 0, 0),
        op(4),
        op(5),
    ]
    yield "T04-boundaries", [
        reset("x"),
        begin(4),
        edit(0, 0, "q"),
        op(16),
        op(4),
        op(5),
        op(6),
        op(7),
        op(9, 0),
        edit(1, 2, "x"),
        edit(9, 8, "oops"),
        edit(1, 1, "y"),
        commit(),
        op(4),
        op(5),
    ]
    yield "T05-restore", [
        reset("🍎"),
        *change(0, 1, "A"),
        op(8),
        *change(0, 1, "B"),
        *change(0, 1, "A"),
        op(4),
        op(4),
        op(4),
        op(5),
        op(5),
        op(5),
    ]
    yield "T06-save-open", [
        reset(),
        begin(),
        edit(0, 0, "start"),
        op(8),
        edit(5, 5, "+"),
        commit(6),
        op(4),
        op(5),
        begin(),
        edit(5, 6),
        edit(5, 5, "+"),
        commit(),
        op(4),
        op(5),
    ]
    yield "T07-fork", [
        reset("x"),
        *change(0, 0, "A", 10),
        *change(1, 1, "B", 20),
        op(4),
        *change(1, 1, "C", 30),
        op(4),
        *change(1, 1, "D", 40),
        op(4),
        op(7),
        op(6),
        op(5),
        op(4),
        op(6),
        op(6),
        op(5),
        op(4),
        op(7),
        op(7),
        op(7),
        op(5),
    ]
    yield "T08-root", [
        reset("x"),
        *change(0, 1, "one", 11),
        op(4),
        *change(0, 1, "two", 12),
        op(4),
        op(6),
        op(11),
        op(5),
        op(12),
        op(5),
        op(4),
        op(7),
        op(5),
        op(4),
        op(9, 1),
        op(5),
    ]
    yield "T09-prune", [
        reset("", 3),
        *change(0, 0, "0"),
        *change(1, 1, "a"),
        op(8),
        op(4),
        *change(1, 1, "b"),
        *change(2, 2, "c"),
        *change(3, 3, "d"),
        op(4),
        op(4),
        op(4),
        op(4),
        op(5),
        op(9, 0),
        op(4),
        op(5),
        op(11),
        op(9, 10),
        op(12),
    ]
    yield "T10-recovery", [
        reset("abc"),
        mark(3, 1),
        begin(12, 2, 1, 1),
        edit(1, 2, "🇧🇷"),
        op(13, 4, 2, 1),
        op(11),
        edit(0, 1),
        op(8),
        commit(8),
        op(12),
        op(4),
        op(5),
        *change(0, 1, "!"),
        op(12),
        op(15),
        op(12),
        op(4),
        op(5),
    ]
    yield "T11-abandon", [
        reset("a"),
        begin(),
        op(13, 4, 1),
        op(11),
        edit(0, 1, "b"),
        op(12),
        op(4),
        *change(0, 1, "z"),
        op(11),
        begin(),
        edit(0, 0, "w"),
        op(12),
        op(4),
        op(12),
        reset(),
        op(12),
    ]
    yield "T12-marks", [
        reset("abcdef"),
        mark(0, 1, 0),
        mark(1, 1),
        mark(2, 2),
        mark(3, 4, 0),
        mark(0, 99),
        begin(),
        edit(1, 4, "👋"),
        edit(2, 2, "X"),
        edit(0, 1),
        commit(2),
        op(4),
        op(5),
        op(11),
        op(4),
        mark(2, 0),
        op(12),
        op(4),
    ]
    yield "T13-wrap", [
        reset("a", 0, 2**64 - 2),
        *change(0, 1, "b"),
        op(4),
        op(5),
        op(8),
        op(11),
        op(4),
        op(12),
    ]
    yield "T14-join", [
        reset("a\rb\nc"),
        mark(0, 1),
        mark(1, 2, 0),
        begin(),
        edit(2, 3),
        edit(2, 2, "X"),
        edit(2, 3),
        commit(4),
        op(4),
        op(5),
        op(11),
        op(4),
        op(12),
        op(4),
    ]
    yield "T15-interior", [
        reset("\r\n\r\n"),
        begin(),
        edit(1, 3, "中"),
        edit(1, 1, "\n"),
        commit(),
        op(4),
        op(5),
    ]
    yield "T16-cap", [
        reset("x" * LIMIT),
        begin(),
        edit(0, 0, "z"),
        edit(MAX, 0, "y"),
        edit(2048, 2052, "👋"),
        commit(4),
        op(4),
        op(5),
    ]
    yield "T17-chunks", [
        reset("y" * 2047 + "\rX\n" + "z" * 6000),
        begin(),
        edit(2048, 2049),
        edit(2048, 2048, "e\u0301"),
        commit(1, 1),
        op(4),
        op(5),
        op(8),
        op(11),
        op(4),
        op(12),
    ]
    for seed in range(18):
        yield f"R{seed:02}", seeded(3907 + seed)


def replay_workload():
    steps = [reset("a" * 65536, 16)]
    for i in range(32):
        at = 30000 + i
        steps += change(at, at + 1, "B", i)
    steps += [op(4), op(5)] * 120
    return steps + [op(14)]


def typing_workload():
    return (
        [reset(), begin()]
        + [edit(i, i, "x") for i in range(1024)]
        + [commit(1024), op(14), op(4), op(14)]
    )
