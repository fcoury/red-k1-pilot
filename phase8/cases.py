"""Documents and events. No network services or installed language servers."""

import random

FILES = {
    "a.txt": "alpha target end\ntarget target\nTarget\n",
    "lib/b.txt": "👋 target β\nTARGET only\n",
    "lib/c.txt": "shelf [1] .*\n",
    "z.txt": "one two\r\ntarget\r\n",
    ".hidden.txt": "target\n",
    ".git/config": "",
    ".gitignore": "*.log\nvendor/\n",
    ".ignore": "*.tmp\n",
    ".rgignore": "notes.dat\n",
    "notes.dat": "target\n",
    "skip.log": "target\n",
    "lib/skip.tmp": "target\n",
    "vendor/generated.txt": "target\n",
    "binary.dat": b"\x00target\n",
}


def edit(line, start, end, text):
    return {
        "range": {
            "start": {"line": line, "character": start},
            "end": {"line": line, "character": end},
        },
        "newText": text,
    }


def requests():
    for name, file, text in [
        (
            "rust",
            "example.rs",
            '\npub fn sample() {\n    let count = 42;\n    let name = "Red";\n    // ready\n}\n',
        ),
        (
            "rust-edit",
            "example.rs",
            '\npub fn sample() {\n    let count = 43;\n    let name = "Red";\n    // changed\n}\n',
        ),
        (
            "rust-undo",
            "example.rs",
            '\npub fn sample() {\n    let count = 42;\n    let name = "Red";\n    // ready\n}\n',
        ),
        (
            "rust-bool",
            "flags.rs",
            "\nfn hello() {\n    let enabled = true;\n    let number = 27;\n}\n",
        ),
        ("json", "sample.json", '\n{"fruit":"apple","b":false,"z":null}\n'),
        ("plain", "plain.txt", '\nlet name = "red";\n'),
    ]:
        yield dict(id=name, op="syntax", file=file, text=text)
    for name, query in [
        ("smart", "target"),
        ("case", "Target"),
        ("literal", ".*"),
        ("none", "absent"),
        ("unicode", "👋"),
        ("empty", ""),
    ]:
        yield dict(id=name, op="search", text=query)
    yield dict(id="cancel-search", op="search", text="target", cancel=True)
    for name, text in [
        ("trim", "abc   \ndef\t\n"),
        ("unicode-format", "👋α   \n"),
        ("no-change", "already\n"),
        ("fail", "fail-format  \n"),
    ]:
        yield dict(id=name, op="format", text=text)
    for name, text, edits in [
        ("utf16", "a👋b\n", [edit(0, 1, 3, "雪")]),
        ("multiple", "abc\ndef\n", [edit(1, 1, 3, "!"), edit(0, 0, 1, "Z")]),
        ("crlf", "a👋b\r\nx\r\n", [edit(0, 3, 4, "!"), edit(1, 0, 0, "✓")]),
        ("split-surrogate", "a👋b\n", [edit(0, 1, 2, "bad")]),
        ("overlap", "abc\n", [edit(0, 0, 2, "A"), edit(0, 1, 3, "B")]),
        ("past-end", "abc\n", [edit(8, 0, 1, "invalid")]),
        ("no-edit", "abc\n", []),
    ]:
        yield dict(id=name, op="edits", text=text, edits=edits)


def variants(seed):
    rng = random.Random(seed)
    for i in range(6):
        word = "".join(rng.choices("abcdefgk", k=7))
        count = rng.randrange(10, 999)
        yield dict(
            id=f"s{i}",
            op="syntax",
            file="test.rs",
            text=f"\nfn {word}() {{\n    let value = {count};\n    // {word}\n}}\n",
        )
        yield dict(id=f"f{i}", op="format", text=word + "  \nalpha\t\n")
        yield dict(
            id=f"e{i}",
            op="edits",
            text=word + "👋ok\n",
            edits=[edit(0, len(word), len(word) + 2, "λ")],
        )
        yield dict(
            id=f"q{i}",
            op="search",
            text=rng.choice(["arg", "rget", "ONE", "only", "two", "shelf", "end", "β"]),
        )
