"""Visible keyboard journeys. Each Python character is one normalized keypress."""

ESC = "\x1b"
REDO = "\x12"
BS = "\x08"
ENTER = "\r"


def visible():
    for name, initial, keys in [
        ("insert", "end\n", "iZeta" + ESC + "u" + REDO),
        ("journey", "end\n", "ia👋漢" + ESC + "02xu" + REDO),
        ("append", "abc", "la!" + ESC + "u" + REDO),
        ("append-end", "hi\n", "A✓" + ESC + "u" + REDO),
        ("empty-insert", "abc", "lli" + ESC + "u"),
        ("empty-line", "\n", "iα" + ESC + "xu" + REDO),
        ("correction", "tail", "iABC" + BS + "z" + ESC + "u" + REDO),
        ("new-line", "abc\n", "li" + ENTER + "é" + ESC + "u" + REDO),
        ("escape", "abcd", "2d" + ESC + "l3" + ESC + "h"),
        ("bounds", "abc", "hhh8l9h$0"),
        ("horizontal", "alpha beta", "3l2h$h0"),
        ("vertical", "one\nx\nthree\n", "lljjkk2j2k"),
        ("starts", "abcd\nxy\n12345", "lj0k$j"),
        ("words", "one two three four", "2wbwbb"),
        ("space", "one  two   three", "ww2b"),
        ("punct", "foo.bar baz", "www2b"),
        ("unicode", "a👋漢z", "lxu" + REDO),
        ("accent", "e\u0301漢 fox", "llhhxu" + REDO),
        ("joined", "👩‍💻 ok", "lxu" + REDO),
        ("flags", "🇧🇷αβ", "xlu" + REDO),
        ("crlf", "one\r\ntwo\r\n", "j0iZ" + ESC + "u" + REDO),
        ("count-x", "abcdef", "l3xu" + REDO),
        ("count-l", "abcdefgh", "2d2lu" + REDO),
        ("delete-l", "abcdef", "d2lu" + REDO),
        ("delete-end", "abcdef", "lld$u" + REDO),
        ("delete-word", "one two three", "dwu" + REDO),
        ("delete-words", "one two three", "d2wu" + REDO),
        ("double-count", "one two three four five", "2d2wu" + REDO),
        ("change", "one two three", "cwcat" + ESC + "u" + REDO),
        ("count-change", "α β γ δ", "c2wX" + ESC + "u" + REDO),
        ("delete-line", "one\ntwo\nthree\n", "ddpu" + REDO),
        ("line-count", "one\ntwo\nthree\nfour", "2ddu" + REDO),
        ("motion-count", "one\ntwo\nthree\n", "d2du" + REDO),
        ("yank-line", "one\ntwo\nthree\n", "yyjpu" + REDO),
        ("yank-word", "one two", "ywpu" + REDO),
        ("yank-chars", "abcdef", "y2llpu" + REDO),
        ("put-before", "abcdef", "llxPu" + REDO),
        ("fork", "abc", "xuiz" + ESC + "u" + REDO),
        ("undo-count", "abcdef", "xx2u2" + REDO),
        ("undo-empty", "hi", "u" + REDO),
        ("dot-x", "abcdefgh", "2x.u" + REDO),
        ("dot-motion", "cat elephant rabbit", "dw.u" + REDO),
        ("dot-insert", "one two three", "iXY" + ESC + "w.u" + REDO),
        ("macro-delete", "abcdef", "qaxq@au" + REDO),
        ("macro-move", "abcdefgh", "qalxq@au" + REDO),
        ("macro-count", "abcdef", "qaxq2@au" + REDO),
        ("macro-insert", "one two three", "qaix" + ESC + "qw@au" + REDO),
        ("invalid-motion", "alpha beta", "diz"),
    ]:
        yield "vim-" + name, 0, initial, keys
    for name, initial, keys in [
        ("insert", "abcdef\n", "iZ!" + ESC + "uU"),
        ("append", "abc\n", "a👋" + ESC + "uU"),
        ("count-motion", "abcdef\n", "2lhdUuU"),
        ("movement", "abcde\nxyz\n", "lljkh"),
        ("selection", "abcde\n", "vlduU"),
        ("delete", "abcde\n", "lduU"),
        ("line", "alpha\nbeta\n", "xduU"),
        ("word", "alpha beta\n", "wduU"),
        ("yank", "alpha\n", "ylpuU"),
        ("unicode", "👋漢ab\n", "lduU"),
        ("multiscalar", "e\u0301漢ab\n", "lduU"),
    ]:
        yield "helix-" + name, 1, initial, keys


def workload():
    return [
        (
            "key-latency",
            0,
            "abc def " * 64 + "\n",
            "i" + "a" * 256 + ESC + "0" + "lh" * 120 + "u" + REDO,
        )
    ]


def variations(seed, count):
    """Bounded structural variations, independent of any particular starting text."""
    import random

    rng = random.Random(seed)
    for i in range(count):

        def word():
            return "".join(rng.choices("abcdefghijk", k=rng.randint(6, 10)))

        initial = " ".join(word() for _ in range(6)) + "\n"
        n = str(rng.randint(1, 3))
        prefix = str(rng.randint(1, 3)) + "l"
        inserted = "".join(rng.choices("xyzwπ漢👋", k=rng.randint(1, 4)))
        vim = [
            "i" + inserted + ESC + "0" + n + "xu" + REDO,
            prefix + n + "xu" + REDO,
            n + "dwu" + REDO,
            "d" + n + "wu" + REDO,
            "2d" + n + "lu" + REDO,
            prefix + "a" + inserted + ESC + "u" + REDO,
            "cw" + inserted + ESC + "u" + REDO,
            "w" + "ywpu" + REDO,
            "dw.u" + REDO,
            "qaxq" + n + "@au" + REDO,
            prefix + "xPu" + REDO,
            "i" + inserted + ESC + "w.u" + REDO,
        ]
        helix = [
            n + "lduU",
            "i" + inserted + ESC + "uU",
            prefix + "ylpuU",
            "wduU",
            "v" + n + "lduU",
            "xduU",
        ]
        template = i % (len(vim) + len(helix))
        yield int(template >= len(vim)), initial, (vim + helix)[template]


def public():
    yield from visible()
    for i, (model, text, keys) in enumerate(variations(873144, 36)):
        yield f"mix-{i:02}", model, text, keys
