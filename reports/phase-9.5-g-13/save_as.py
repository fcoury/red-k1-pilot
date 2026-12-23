"""Reproduce the difference while a renamed file awaits its replacement outline."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g13"))
from cases_chain import case, PATH, sym
from reference_chain import (
    WORK,
    PROFILES,
    red,
    opened,
    send,
    wait,
    command,
    request,
    respond,
    stable,
)
from review_chain import initial
from verify_chain import fixed, verify, host, require


def check(exe, vm):
    fixture = case("save-as")
    dest = "lib/paint.rs"
    with opened(exe, fixture, vm) as (root, run):
        (root / "lib").mkdir()
        initial(root, run, fixture)
        send(run, "2j8l")
        wait(run, lambda s: s[0].endswith(" draw"))
        command(run, "w " + dest)
        request(root, run, 2, dest)
        label = stable(run, fixture)["trail"]["text"]
        if vm:
            require(label == "lib   paint.rs", "old file identity survived rename")
        else:
            require(label.startswith("src ") and label.endswith(" draw"), "Red behavior changed")
        require((root / dest).read_bytes() == (root / PATH).read_bytes(), "Save As changed bytes")
        respond(root, 2, result=[sym("fresh")])
        wait(run, lambda s: s[0].startswith("lib ") and s[0].endswith(" fresh"))
        return label


if __name__ == "__main__":
    fixed()
    data = json.loads((WORK / "verified.json").read_bytes())
    verify(data)
    for profile in PROFILES:
        print("Rust", profile, check(red(profile), None))
    for profile in host.MODES:
        print("K1", profile, check(host.program(profile), host.worker(profile)))
    verify(data)
