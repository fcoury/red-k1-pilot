"""Inputs with the same logical saved data on both hosts."""

import random
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "reference/plugins/session_restore.lua"
FILES = {
    "a.txt": "alpha document\nabc a\n",
    "b.txt": "beta document\nxyz b\n",
    "c.txt": "gamma file\nother\n",
}


def entry(index, name, x=2, y=1, dirty=False):
    return dict(index=index, path=name, dirty=dirty, cursor=dict(x=x, y=y), viewport_top=0)


def case(name, buffers=None, focus=1, version=2, paths=(), stale=False, absolute=False, files=None):
    if buffers is None:
        buffers = [entry(0, "a.txt"), entry(1, "b.txt")]
    cursor = next((b["cursor"] for b in buffers if b["index"] == focus), dict(x=0, y=0))
    view = dict(
        kind="window", buffer_index=focus, cx=cursor["x"], cy=cursor["y"], vtop=0, vleft=0, vx=0
    )
    saved = dict(
        version=version,
        cwd="$other" if stale else "$root",
        saved_at=1,
        buffers=buffers,
        current_buffer_index=focus,
        window_layout=dict(active_window_id=0, root=view),
    )
    if version == 2:
        saved["panels"] = dict(panels=[], focused=None)
    return dict(
        name=name,
        saved=saved if version else None,
        files=files or FILES,
        paths=list(paths),
        absolute=absolute,
    )


def public():
    yield case("two")
    yield case("single", [entry(0, "c.txt")], 0)
    yield case("explicit", paths=["c.txt"])
    yield case("explicit-pair", paths=["b.txt", "a.txt"])
    yield case("absent", version=0)
    yield case("v1", version=1)
    yield case("unsupported", version=7)
    yield case("foreign", stale=True)
    yield case("empty", [])
    yield case("absolute", absolute=True)
    yield case("dirty", [entry(0, "a.txt"), entry(1, "b.txt", dirty=True)])
    yield case("missing", [entry(0, "a.txt"), entry(1, "missing.txt")])
    yield case("all-skipped", [entry(0, "missing.txt"), entry(1, "b.txt", dirty=True)])
    yield case("sparse", [entry(2, "c.txt", 1, 0), entry(8, "a.txt", 0, 1)], 8)
    yield case("duplicate", [entry(0, "a.txt"), entry(1, "a.txt")], 0)
    yield case("unicode", [entry(0, "snow.txt", 2, 0)], 0, files={"snow.txt": "雪λsky\nred\n"})
    yield case("third", [entry(0, "a.txt"), entry(1, "b.txt"), entry(2, "c.txt")], 2)


def variants(seed):
    rng = random.Random(seed)
    for n in range(24):
        names = rng.sample(list(FILES), rng.randint(1, 3))
        ids = sorted(rng.sample(range(10), len(names)))
        entries = [entry(i, k, rng.randrange(4), rng.randrange(2)) for i, k in zip(ids, names)]
        yield case(
            f"session-{n}",
            entries,
            rng.choice(ids),
            version=rng.choice([1, 2]),
            absolute=rng.choice([True, False]),
        )
