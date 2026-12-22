"""Vim search journeys for both terminals."""

from pathlib import Path
import random

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/cool_search.lua"
TEXT = "red one RED\ncat red dog\nend red\n"


def case(name, *steps, active=True, text=TEXT, other="red end\nanother red\n"):
    return dict(name=name, active=active, steps=steps, files={"a.txt": text, "b.txt": other})


def public():
    yield case("movement", "/red", "Enter", "j", "n", "N", "h")
    yield case("insert", "/red", "Enter", "i", "Escape", "n")
    yield case("plugin-disabled", "/red", "Enter", "j", "i", "Escape", ":noh", "n", active=False)
    yield case("reverse", "?red", "Enter", "n", "N", "k")
    yield case("wrap", "/red", "Enter", "n", "n", "N", "n")
    yield case("clear", "/red", "Enter", ":nohlsearch", "n", ":noh", "N")
    yield case("cancel", "/cat", "Escape", "/red", "Enter", "/cat", "Escape", "n")
    yield case("empty", "/red", "Enter", "/", "Escape", "n")
    yield case("word", "*", "n", "N", "j", "*")
    yield case("switch", "/red", "Enter", ":bn", "n", ":bp", "N")
    yield case("switch-disabled", "/red", "Enter", ":bn", ":bp", active=False)
    yield case("reload", "/red", "Enter", ":e!", "n")
    yield case("miss", "/zzz", "Enter", "n", "/cat", "Enter")
    yield case("draft", "/rex", "Backspace", "d", "Enter", "j")
    yield case("regex", "/r.d", "Enter", "n", "N")
    yield case("case", "/RED", "Enter", "n", "j")
    yield case("unicode", "/雪", "Enter", "n", "N", "h", text="a雪x\nhi雪!\n雪 here\n")
    yield case("crlf", "?red", "Enter", "N", "i", "Escape", text=TEXT.replace("\n", "\r\n"))


def variants(seed):
    rng = random.Random(seed)
    for i in range(24):
        word = rng.choice(["fox", "azure", "lake", "silver", "green", "orca"])
        text = "".join("p" * rng.randint(1, 9) + " " + word + " end\n" for _ in range(4))
        yield case(
            f"navigation-{i}",
            rng.choice("/?") + word,
            "Enter",
            rng.choice("nN"),
            rng.choice("hl"),
            "n",
            text=text,
            active=rng.choice([True, False]),
        )
