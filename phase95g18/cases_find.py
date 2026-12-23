"""Saved-file searches in an isolated workspace, with no external provider."""

from pathlib import Path
import random

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/project_search.lua"
SOURCE = "src/ink.txt"
TEXT = "amber kite\n  Cobalt leaf\nred cobalt star\nCobalt cobalt\n"


def case(name, *queries, text=TEXT, files=None, light=False):
    return dict(name=name, files={SOURCE: text, **(files or {})}, queries=queries, light=light)


def public():
    yield case("open")
    yield case("one", "amber")
    yield case("miss", "maple98")
    yield case("repeated", "cobalt")
    yield case("case", "Cobalt")
    yield case("caps", "COBALT")
    yield case("clear", "amber", "")
    yield case("replace", "amber", "star", "kite")
    yield case("retype", "star", "star7", "star")
    yield case("zero", "no789", "amber")
    yield case("nested", "poppy", files={"lib/a.txt": "line one\npoppy\n"})
    yield case("hidden", "poppy", files={".stash/a.txt": "poppy\n"})
    yield case("unicode", "poppy", text="画 🌙 poppy\n")
    yield case("utf8", "café", text="ok\n  café noir\n")
    yield case("line", "^amber", text="first\namber\nxamber\n")
    yield case("number", "blue[0-9]+", text="blue12\nblue sky\n")
    yield case("or", "kite|star")
    yield case("ending", "kite$")
    yield case("recover", "[", "amber")
    yield case("light", "kite", light=True)
    yield case("missing-lf", "peach", text="fresh peach")
    yield case("duplicate", "plum", text="plum plum plum\n")


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        token = f"violet{rng.getrandbits(32):08x}"
        prefix = rng.choice(["", "    ", "café ", "画 "])
        text = "seed\n" * rng.randrange(4) + prefix + token + " test\n"
        query = [token, token.upper(), token + "z", "^.*" + token][i % 4]
        yield case(f"reserved-{i}", query, text=text, light=bool(i % 3))
