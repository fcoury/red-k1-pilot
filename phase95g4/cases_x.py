"""Terminal input and document contents shared by both hosts."""

from pathlib import Path
import random

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/session_restore.lua"
FILES = {
    "a.txt": "alpha file\nbanana sky\nlast row\n",
    "b.txt": "beta file\nbright star\nother\n",
    "c.txt": "gamma file\nblue mist\nend here\n",
}


def case(name, *steps, paths=("a.txt", "b.txt"), quit="qa", files=None, explicit=(), wrap=False):
    return dict(
        name=name,
        steps=list(steps),
        paths=list(paths),
        quit=quit,
        files=files or FILES,
        explicit=list(explicit),
        wrap=wrap,
    )


def public():
    yield case("dirty-active", "jll", "iZ<Esc>", quit="qa!")
    yield case("dirty-hidden", "jll", "iZ<Esc>", ":bn", "ll", quit="qa!")
    yield case("clean")
    yield case("single", "jll", paths=["a.txt"], quit="q")
    yield case("cycle", "jll", ":bn", "jl")
    yield case("empty", paths=[])
    yield case("discard-all", "ix<Esc>", ":bn", "iy<Esc>", quit="qa!")
    yield case("save-quit", "jll", "iX<Esc>", quit="wq")
    yield case("saved-then-switch", "ix<Esc>", ":w", ":bn", "jll")
    yield case("three", ":bn", "jll", ":bn", "l", paths=list(FILES))
    yield case("precedence", ":bn", "jll", explicit=["c.txt"])
    yield case("undo", "iX<Esc>", "u")
    yield case("unicode", "ll", paths=["snow.txt"], files={"snow.txt": "雪α🌕sky\nsecond line\n"})
    yield case("wrapped", "jl", wrap=True)
    yield case("spaces", "jl", paths=["my notes.txt"], files={"my notes.txt": "one\ntwo\n"})
    yield case("crlf", "jl", paths=["crlf.txt"], files={"crlf.txt": "line\r\nagain\r\n"})


def variants(seed):
    rng = random.Random(seed)
    for i in range(24):
        paths = rng.sample(list(FILES), rng.randrange(1, 4))
        edits = rng.choice([True, False])
        steps = ["j" * rng.randrange(3) + "l" * rng.randrange(1, 4)]
        if edits:
            steps += ["ix<Esc>"]
        if len(paths) > 1 and rng.choice([True, False]):
            steps += [":bn", "l" * rng.randrange(1, 4)]
        yield case(
            f"exit-{i}",
            *steps,
            paths=paths,
            wrap=rng.choice([True, False]),
            quit="qa!" if edits else "qa",
        )
