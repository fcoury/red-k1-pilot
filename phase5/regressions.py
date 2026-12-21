"""Additional public trials found during review, kept separate from the frozen score."""

from cases import ENTER, ESC, REDO, visible


def _coordinator_cases():
    for i, text in enumerate(("abc", "abc\n", "a\nb\n", "a\nb", "a\r\nb\r\n", "\n", "")):
        for cmd in ("ddp", "yyjp", "jddp", "A!" + ESC):
            yield f"line-{i}-{cmd[:2]}", 0, text, cmd + "u" + REDO
        for cmd in ("xd", "vld", "iX" + ESC):
            yield f"range-{i}-{cmd[:2]}", 1, text, cmd + "uU"

    # One macro invocation is one node. Within that node, adjacent insert
    # actions still replay individually. Test both boundaries with
    # separate commands, repeated invocations and more than one typed key.
    for i, text in enumerate(("abc", "ab\n", "one two\n")):
        for name, body, playback in [
            ("append", "A!" + ESC, "2@a"),
            ("multichar", "A!!" + ESC, "2@a"),
            ("simple-insert", "i!" + ESC, "2@a"),
            ("multikey", "Axy" + ESC, "3@a"),
            ("replace", "xA!" + ESC, "2@a"),
            ("trailing-motion", "xl", "2@a"),
            ("after-cursor", "aX" + ESC, "2@a"),
            ("separate", "A!" + ESC, "@a@@"),
            ("twice", "A!" + ESC + "A?" + ESC, "@a"),
        ]:
            yield f"macro-{name}-{i}", 0, text, "qa" + body + "q" + playback + "u" + REDO

    for i, text in enumerate(("一二三\n", "👋🙂a", "a\u0301b\n", "👩\u200d💻 abc\n")):
        for cmd in ("lx", "xP", "la!" + ESC):
            yield f"cluster-vim-{i}-{cmd[:2]}", 0, text, cmd + "u" + REDO
        for cmd in ("ld", "vld", "ylp"):
            yield f"cluster-helix-{i}-{cmd}", 1, text, cmd + "uU"


def check_macro(rows):
    states = dict(rows)["macro-append-0"]
    observed = [
        (state["text"], state["revision"], state["current"], state["nodes"])
        for state, _ in states[-3:]
    ]
    expected = [("abc!!!", 3, 2, 2), ("abc!", 5, 1, 2), ("abc!!!", 7, 2, 2)]
    if observed != expected:
        raise ValueError(f"macro edit boundaries changed: {observed!r}")


def _reader_cases():
    for name, model, _, keys in visible():
        for i, text in enumerate(
            (
                "a",
                "\n",
                "a b\n",
                "e\u0301x 🇧🇷z\n",
                "👩‍💻 hello! abc",
                "x\r\ny\r\n",
                "  a  b \n  c\n",
                "one\ntwo\nthree",
                "abc!déf?g",
            )
        ):
            yield f"vary-{name}-{i}", model, text, keys

    for name, text, cmd in [
        ("blank-change", "\n    next line", "cwX" + ESC),
        ("blank-delete", "\n    next line", "dw"),
        ("count-change", " a b", "c2wX" + ESC),
        ("count-delete", "a\n\nb c", "d2w"),
        ("put-indent", " a\nb\n", "ddp"),
        ("dot-empty", "a", "dw."),
        ("dot-line", "a\nb", "dw."),
        ("crlf", "x\r\n", "lx"),
        ("crlf-line", "a\r\nb\r\n", "ddp"),
        ("crlf-yank", "a\r\nb\r\n", "yyjp"),
        ("symbol", "a©b c", "dw"),
        ("narrow-space", "a\u202fb c", "dw"),
        ("accent", "", "ie\u0301" + ESC),
        ("indent", "\tfoo", "li" + ENTER + "é" + ESC),
        ("replay", "abcde", "qaxq3@a"),
        ("dot-accent", "a b", "ie\u0301x" + ESC + "w."),
        ("dot-cluster", "a b", "ie\u0301" + ESC + "w."),
        ("dot-cluster-short", "a", "ie\u0301" + ESC + "w."),
        ("dot-accent-short", "a", "ie\u0301x" + ESC + "w."),
        ("dot-flag", "ab", "i🇧🇷" + ESC + "w."),
        ("dot-joined", "a b", "i👩‍💻" + ESC + "w."),
        ("indent-short", "\ta", "li" + ENTER + "é" + ESC),
        ("indent-lf", "\tabc\n", "li" + ENTER + "é" + ESC),
        ("indent-only", "\t", "li" + ENTER + "é" + ESC),
        ("indent-blank", "\t ", "li" + ENTER + "é" + ESC),
    ]:
        yield "edge-" + name, 0, text, cmd + "u" + REDO

    for i, text in enumerate(("e\u0301x y", "ab\r\ncd", "  a b\n", "\n", "ab cd\n")):
        yield f"helix-word-edge-{i}", 1, text, "wduU"
    yield "indent-open", 0, "\t", "i" + ENTER


def review():
    """Keep names stable when a minimized witness duplicates a larger sweep."""
    seen = set()
    for group in (_coordinator_cases, _reader_cases):
        for name, model, text, keys in group():
            if (model, text, keys) not in seen:
                seen.add((model, text, keys))
                yield name, model, text, keys
