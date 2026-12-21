"""Public Phase 6.5 review cases. No changes to earlier expected traces."""


def editing():
    for i, text in enumerate(("ab\rcd", "ab\r\ncd", "ab\ncd", "ab\r", "ab\rcd\r")):
        yield f"delete-break-{i}", 0, text, "llxu\x12"
    for i, ending in enumerate(("\r", "\r\n", "\n")):
        for j, (initial, keys) in enumerate(
            [
                ("a" + ending, "ldlu\x12"),
                ("a" + ending, "lyl"),
                ("ba" + ending, "lxu\x12"),
                ("a" + ending + "b" + ending, "jldlu\x12"),
                ("a" + ending + "b" + ending, "jlxhxu\x12"),
                ("a" + ending + "b" + ending, "jliX\x1bu\x12"),
                ("x" + ending + "漢" + ending, "jlxhxu\x12"),
                ("x" + ending + "e\u0301" + ending, "jlxhxu\x12"),
            ]
        ):
            yield f"line-end-{i}-{j}", 0, initial, keys
    for i, token in enumerate(
        (
            "⌚",
            "⏰",
            "〽",
            "⛄",
            "🕰",
            "⚡",
            "™",
            "‼",
            "❗",
            "❄️",
            "❓",
            "➕",
            "❌",
            "⌨",
            "☺",
            "☆",
            "♣",
            "♫",
            "✈",
            "💕",
            "⤴",
            "⛔",
            "←",
            "⊕",
            "⌘",
            "➡",
            "〰",
            "❶",
            "👋",
            "👋\n",
            "👋!",
            "👋a",
            "👋 world",
            "👋🏻a",
            "👩‍💻",
            "👋🏽",
            "+",
            "€",
            "❤️",
            "©",
            "★",
            "→",
            "⚽",
            "☀",
            "♾",
            "✂",
            "✓",
            "🇧🇷",
            "!",
            "¥",
        )
    ):
        yield f"category-{i}", 1, "e\u0301" + token, "wduU"


def cases(phase):
    for name, model, text, keys in editing():
        yield (name, model, text, keys) if phase == 5 else (name, 80, 24, model, text, keys)
    for motion in ("$", "w"):
        case = (0, "ab\rcd", "lld" + motion + "u\x12")
        size = () if phase == 5 else (80, 24)
        yield f"cr-motion-{motion}", *size, *case
    if phase == 5:
        return
    from harness import VERTICAL, HORIZONTAL, FOCUS

    for i, end in enumerate(("\r", "\r\n", "\n")):
        yield f"sibling-{i}", 80, 24, 0, "b\na" + end, ["j", "l", VERTICAL, "x", FOCUS]
        yield f"right-{i}", 80, 24, 0, "ba" + end, ["l", "l", VERTICAL, "x", FOCUS]
    for i, key in enumerate("ixl0$wdk\x1baA"):
        yield f"short-{i}", 48, 10, 0, "a\n" * 5, [HORIZONTAL, "3", "j", key]
    for i, (text, keys) in enumerate(
        [
            ("ab\n", "ddu"),
            ("ab\n", "ddp"),
            ("ab", "ddu"),
            ("ab", "ddp"),
            ("", "iab\r\x1b"),
            ("ab\ncd\n", "2ddu"),
            ("ab\ncd\n", "2ddp"),
        ]
    ):
        yield f"follow-{i}", 80, 24, 0, text, [VERTICAL, *keys, FOCUS]
    yield "follow-delete", 80, 24, 0, "ab\n", [VERTICAL, *"ddu", FOCUS, "x"]
    yield "short-word", 48, 10, 0, "a\n" * 5, [HORIZONTAL, *"2jw"]

    from harness import resize

    for i, layout in enumerate((VERTICAL, HORIZONTAL, resize(78, 22))):
        for j, keys in enumerate(("diz", "u", "\x12")):
            yield f"notice-{i}-{j}", 80, 24, 0, "a\nb\nc\n", [*keys, layout]
    for i, keys in enumerate(("diz", "dddu", "dddu\x12")):
        yield f"focus-notice-{i}", 80, 24, 0, "a\nb\nc\n", ["j", VERTICAL, *keys, FOCUS]
