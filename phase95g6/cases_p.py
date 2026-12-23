"""Visible journeys and fresh, deterministic variations for one progress owner."""

from pathlib import Path
import random

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/fidget.lua"
DOC = "fn main() {\n    work();\n}\n"
SPIN = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"


def step(kind, signal, token="project", **data):
    return dict(signal=signal, params=dict(token=token, value=dict(kind=kind, **data)))


def case(name, *steps, light=False):
    return dict(name=name, steps=list(steps), light=light)


def public():
    first = step("begin", "Indexing", title="Indexing")
    update = step("report", "Parsing", message="Parsing", percentage=60)
    finish = step("end", "✔", message="Done")
    yield case("lifecycle", first, update, finish)
    yield case(
        "numeric",
        step("begin", "Building", 4, title="Building", percentage=0),
        step("report", "Files", 4, message="Files", percentage=100),
        step("end", "✔", 4),
    )
    yield case("light", first, finish, light=True)
    yield case(
        "multiple",
        first,
        step("begin", "Second", 2, title="Second"),
        update,
        step("end", "Partial", 2, message="Partial"),
        finish,
    )
    yield case("reuse", first, finish, step("begin", "Restarted", title="Restarted"))
    yield case(
        "without-begin", step("report", "Scanning", message="Scanning", percentage=45), finish
    )
    yield case("rename", first, step("report", "Renamed", title="Renamed"))
    yield case("resize", first, dict(resize=[64, 18]), update, dict(resize=[90, 27]), finish)
    yield case("elide", first, step("report", "…", message="0123456789" * 8))
    yield case("unicode", step("begin", "日本語", title="日本語", message="ação"), finish)
    yield case("unknown-end", step("end", "Completed", 8))
    yield case("default", step("begin", "In progress..."), finish)


def variants(seed):
    rng = random.Random(seed)
    for i in range(16):
        token = rng.choice([rng.randrange(1000), f"work-{i}"])
        label = rng.choice(["Compiling", "Finding", "Indexing", "Loading"]) + str(i)
        message = rng.choice(["cache", "files", "symbols", "project"]) + str(i)
        yield case(
            f"token-{i}",
            step("begin", label, token, title=label),
            step("report", message, token, message=message, percentage=rng.randrange(101)),
            step("end", "✔", token, message="Finished"),
            light=bool(rng.randrange(2)),
        )
