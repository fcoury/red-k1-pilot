"""Terminal review probes. Run both Red profiles before checking a changed editor."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import resource
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal import WORK, RED, start, launch, wait, rows
from harness import closed, disk, step, observe, digest, encode
from pty_checks import terminal, END
from check import binary, verify_binaries
from freeze import fixed

HELIX = 'editing_model = "helix"'
NORMAL = "wrap = false"
TEXT = "abc\ndef\n"
CRLF = "abc\r\ndef\r\n"


def journeys():
    for name, settings, keys in [
        ("helix-tab", HELIX, "X"),
        ("helix-tab-config", HELIX + "\nexpandtab = true\ntabstop = 8", "X"),
        ("helix-delete-tab", HELIX, "@BSpace"),
        ("helix-literal-tab", HELIX, ""),
    ]:
        extra = [keys, "X<Esc>"] if keys.startswith("@") else [keys + "<Esc>"]
        yield name, settings, TEXT, ["i", "@Tab", *extra, ":w"]
    for arrow in ("Left", "Down"):
        for save in (True, False):
            yield f"arrow-{arrow}-{save}", NORMAL, TEXT, [
                "iX",
                "@" + arrow,
                "Y<Esc>",
                *([":w"] if save else []),
                "u",
                ":w",
            ]
    yield "repeat-arrow", NORMAL, TEXT, ["iX", "@Left", "Y<Esc>", "j.", ":w"]
    yield "repeat-paste", NORMAL, TEXT, ["i", "%hello\nworld", "<Esc>", "j.", ":w"]
    yield "switch-split", NORMAL, TEXT, [
        ":vsplit b.txt",
        "@C-w w",
        "j",
        "@C-w w",
        ":bp",
        "iX<Esc>",
        ":w",
    ]
    yield "helix-enter", HELIX, CRLF, ["i", "@Enter", "X<Esc>", ":w"]
    yield "join-crlf", NORMAL, CRLF, ["ji", "@BSpace", "X<Esc>", ":w"]


def journey(program, case):
    name, config, text, actions = case
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "a.txt").write_bytes(text.encode())
        (root / "b.txt").write_bytes(b"uvw\nxyz\n")
        saves = []
        with launch(program, root, ["a.txt"], config) as run:
            start(run)
            for a in actions:
                if a.startswith("@"):
                    run("send-keys", "-t", "pilot", *a[1:].split())
                elif a.startswith("%"):
                    run("load-buffer", "-", stdin=a[1:])
                    run("paste-buffer", "-p", "-d", "-t", "pilot")
                    wait(run, lambda r: "hello" in r[0])
                else:
                    step(run, a)
                if a.startswith(":"):
                    frame = wait(
                        run,
                        lambda r: not r[-1].startswith(":") and (a != ":w" or "[+]" not in r[-2]),
                    )
                    if a == ":w":
                        s = observe(frame, root)
                        saves.append({k: s[k] for k in ("label", "disk", "dirty", "position")})
            step(run, ":qa!")
            closed(run)
        return name, saves


def records(program):
    with ThreadPoolExecutor(max_workers=3) as pool:
        return dict(pool.map(lambda case: journey(program, case), journeys()))


def compare(expected, actual):
    if expected != actual:
        raise ValueError({k: (v, actual.get(k)) for k, v in expected.items() if v != actual.get(k)})


def guarded_paths(program):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        a, b = root / "a.txt", root / "b.txt"
        a.write_bytes(b"abc\n")
        b.write_bytes(b"def\n")
        # Exercise volume case folding where available.
        alias = "A.txt" if (root / "A.txt").exists() else "./a.txt"
        other = "B.txt" if (root / "B.txt").exists() else "./b.txt"
        with launch(program, root, ["a.txt", alias]) as run:
            start(run)
            step(run, "iX<Esc>")
            wait(run, lambda s: "Xabc" in s[0])
            step(run, ":bn")
            wait(run, lambda s: not s[-1].startswith(":"))
            step(run, ":w")
            wait(run, lambda s: "[+]" not in s[-2] and not s[-1].startswith(":"))
            if a.read_bytes() != b"Xabc\n":
                raise ValueError("duplicate buffer for file alias")
            step(run, ":qa!")
            closed(run)
        with launch(program, root, ["a.txt", "b.txt"]) as run:
            start(run)
            step(run, "iZ<Esc>")
            step(run, ":w! " + other)
            wait(run, lambda s: "[+]" in s[-2] and "open" in s[-1].lower())
            if b.read_bytes() != b"def\n":
                raise ValueError("overwrote another open file")
            step(run, ":qa!")
            closed(run)
        (root / "sub").mkdir()
        (root / "other").mkdir()
        for name in ("sub", "other"):
            (root / name / "a.txt").write_text("abc\n")
        with launch(program, root, ["sub/a.txt", "other/a.txt"]) as run:
            start(run)
            step(run, "iX<Esc>")
            wait(run, lambda s: "Xabc" in s[0])
            (root / "sub").rename(root / "before")
            (root / "sub").symlink_to("other")
            step(run, ":w")
            wait(run, lambda s: "[+]" in s[-2] and s[-1] and not s[-1].startswith(":"))
            if any(
                (root / name / "a.txt").read_bytes() != b"abc\n" for name in ("before", "other")
            ):
                raise ValueError("save redirected through a replacement parent")
            step(run, ":qa!")
            closed(run)
        return {"alias": alias, "open_buffer": other, "redirected_parent": "refused"}


def interrupted(program):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        p = root / "a.txt"
        p.write_bytes(b"abc\n")
        with terminal(program, root, ["a.txt"]) as (t, _):
            os.write(t.master, b"\x1b[200")
            time.sleep(0.14)
            os.write(t.master, b"~iY\x1b:w\r\x1b[201~")
            t.through(END)
            t.type("iX\x1b")
            t.finish(":wq\r")
        if p.read_bytes() != b"Xabc\n":
            raise ValueError("partial paste was interpreted as commands")

        def limited():
            resource.setrlimit(
                resource.RLIMIT_FSIZE, (2, resource.getrlimit(resource.RLIMIT_FSIZE)[1])
            )

        with terminal(program, root, ["a.txt"], before_exec=limited) as (t, _):
            t.type("iABC\x1b:w")
            message = t.key(b"\r")
            if b"error" not in message.lower() or t.proc.poll() is not None:
                raise ValueError(f"write failure did not return to the editor {message[-170:]!r}")
            if p.read_bytes() != b"Xabc\n" or list(root.glob(".red-k1-*")):
                raise ValueError("short write corrupted data or leaked a staged file")
            t.finish(":q!\r")
        return ["fragmented paste", "failed write, clean exit and terminal restoration"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scored", action="store_true", help="check the scored binaries")
    manifest = "verified.json" if parser.parse_args().scored else "public.json"
    fixed()
    verified = json.loads((WORK / manifest).read_bytes())
    verify_binaries(verified)
    ref = records(RED / "release/red")
    compare(json.loads(Path(__file__).with_name("review.json").read_bytes()), ref)
    compare(ref, records(RED / "debug/red"))
    report = {"reference": digest(encode(ref)), "builds": {}}
    for mode in ("debug", "release", "sanitize", "asan"):
        program = binary(mode)
        compare(ref, records(program))
        report["builds"][mode] = {
            "matched": len(ref),
            "paths": guarded_paths(program),
            "interruptions": interrupted(program),
        }
        print(
            mode, len(ref), "saved-byte comparisons and five regression checks passed", flush=True
        )
    verify_binaries(verified)
    (WORK / "regressions.json").write_text(json.dumps(report, indent=2) + "\n")
