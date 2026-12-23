"""Additional real input and position comparisons, including multi-file ordering."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_find import WORK, host, fixed, verify, require
from reference_find import red, PROFILES, record, compare
from cases_find import case


def more():
    for i, q in enumerate(
        [
            "juniper",
            "Juniper",
            "JUNIPER",
            "^juniper",
            "juniper$",
            "juniper[23]",
            "juniper[0-9]+",
            "juniper2|juniper3",
            r"\bjuniper\b",
            "(?i)JUNIPER",
            "junip.r",
            "juni(per|por)",
            "junipers?",
            "juniper.+",
            "juniper[2-8]$",
            "juniper2.*juniper3",
        ]
    ):
        yield case(
            f"expression-{i}",
            q,
            text="juniper2 juniper3\n  Juniper\nJUNIPER9\nxxjuniper\n",
            light=i % 2 == 1,
        )
    yield case("crlf", "violet88", text="heading\r\nface violet88\r\n")
    yield case("mixed-unicode", "violet88", text="í 🌙 a\u0301 violet88\n")
    yield case("many-on-line", "violet88", text="violet88 twice violet88\n")
    yield case("regain", "violet88", "[", "violet88", text="violet88 once\n")
    yield case("replacement", "cobalt", "amber", "cobalt", "")
    yield case("empty-doc", "violet88", text="")
    yield case("levels", "violet88", files={"lib/foo/two.txt": "  violet88 now\n"})
    yield case(
        "multi", "violet88", files={"lib/foo/a.txt": "  violet88 now\n", "b.txt": "more violet88\n"}
    )


def extra(exe, vm, c):
    data = record(exe, c, vm)
    if c["name"] == "multi":
        view = data["frames"][-1]
        require(len(view["items"]) == 2 and view["selected"] == view["items"][:1], "first item")
        view["items"].sort()
        view["selected"] = "first"
    return data


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    results = {}
    first = None
    for mode in [*("rust-" + p for p in PROFILES), *host.MODES]:
        exe, vm = (
            (red(mode[5:]), None)
            if mode.startswith("rust-")
            else (host.program(mode), host.worker(mode))
        )
        with ThreadPoolExecutor(max_workers=3) as pool:
            actual = list(pool.map(lambda c: extra(exe, vm, c), more()))
        if first is None:
            first = actual
        compare(first, actual)
        results[mode] = [r["name"] for r in actual]
        print(mode, len(actual), "additional searches matched", flush=True)
    verify(info)
    (WORK / "regressions.json").write_text(json.dumps(results, indent=2) + "\n")
