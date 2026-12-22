"""Exercise native CLI errors, settings, write guards and independent buffer histories."""

from contextlib import contextmanager
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import binary, verify_binaries
from freeze import fixed
from harness import closed, step
from terminal import WORK, launch, environment, rows, start, wait


def expect(ok, message):
    if not ok:
        raise ValueError(message)


def cli(program):
    results = []
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / "bad.txt").write_bytes(b"\xc0\x80")
        (root / "large.txt").write_bytes(b"x" * (512 * 1024 + 1))
        (root / "valid.toml").write_text(
            'editing_model="helix"\nwrap=false\ntheme="red-light.json"\n'
        )
        (root / "red").mkdir()
        (root / "red/config.toml").symlink_to("../valid.toml")
        (root / "linked.toml").symlink_to(root / "red/config.toml")
        (root / "bad-link.toml").symlink_to("bad-0.toml")
        (root / "dir-link.toml").symlink_to("red")
        for i, bad in enumerate(
            (
                "tabstop=0",
                'wrap="yes"',
                'theme="missing"',
                'editing_model="invalid"',
                "wrap=true\nwrap=false",
            )
        ):
            (root / f"bad-{i}.toml").write_text(bad)
        checks = [
            (["--help"], True, "usage"),
            (["--version"], True, "red"),
            (["--misspelled"], False, "option"),
            (["--config"], False, "path"),
            (["--check-config", "--config", "valid.toml"], True, "ok"),
            (["--check-config"], True, "configuration ok"),
            (["--check-config", "--config", "linked.toml"], True, "configuration ok"),
            (["--check-config", "--config", "bad-link.toml"], False, "tabstop"),
            (["--check-config", "--config", "dir-link.toml"], False, "regular file"),
            (["linked.toml"], False, "refusing to follow a link"),
            (["bad.txt"], False, "utf-8"),
            (["large.txt"], False, "too large"),
            (["."], False, "file"),
            ([], False, "terminal"),
        ]
        checks += [
            (["--config", f"bad-{i}.toml", "--check-config"], False, "config") for i in range(5)
        ]
        for args, ok, pattern in checks:
            p = subprocess.run(
                [program, *args],
                cwd=root,
                env=environment(root),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=6,
            )
            message = p.stdout if ok else p.stderr
            expect(
                p.returncode >= 0
                and (p.returncode == 0) == ok
                and pattern in message.lower()
                and "\x1b" not in message
                and "Sanitizer" not in message,
                f"unexpected result {args}: {p.returncode}, {message[:350]!r}",
            )
            results.append(args)
    return results


@contextmanager
def editing(program, settings="wrap = false", extra=()):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        a, b = root / "a.txt", root / "b.txt"
        a.write_text("abc\ndef\n")
        b.write_text("other\n")
        with launch(program, root, ["a.txt", *extra], settings) as run:
            start(run)
            yield run, a, b
            step(run, ":qa!")
            closed(run)
        expect(not list(root.glob(".red-k1-*")), "leftover save files")


def guard_checks(program):
    results = []
    with editing(program) as (run, a, b):
        original = a.read_bytes()
        step(run, "iX<Esc>")
        wait(run, lambda s: "Xabc" in s[0])
        with a.open("rb") as locked:
            fcntl.flock(locked, fcntl.LOCK_EX)
            step(run, ":w")
            wait(run, lambda s: "locked" in s[-1].lower() and "[+]" in s[-2])
            expect(a.read_bytes() == original, "overwrote a locked file")
        a.chmod(0o400)
        step(run, ":wq")
        wait(run, lambda s: "denied" in s[-1].lower() and "[+]" in s[-2])
        expect(a.read_bytes() == original, "overwrote a read-only file")
        a.chmod(0o640)
        a.unlink()
        step(run, ":w")
        wait(run, lambda s: "changed" in s[-1].lower() and "[+]" in s[-2])
        expect(not a.exists(), "recreated a deleted file without force")
        step(run, ":w!")
        wait(run, lambda s: "[+]" not in s[-2] and a.exists())
        expect(a.read_bytes() == b"X" + original, "failed to recover the in-memory edits")
        results.extend(["locked", "read-only wq", "external deletion", "force after failure"])
        a.write_bytes(b"outside\n")
        step(run, ":e!")
        wait(run, lambda s: "outside" in s[0])
        step(run, "iY<Esc>")
        wait(run, lambda s: "Youtside" in s[0])
        step(run, ":w")
        wait(run, lambda s: "[+]" not in s[-2])
        expect(a.read_bytes() == b"Youtside\n", "reloaded contents not used as save baseline")
        results.append("reload conflict baseline")
    with editing(program, extra=["b.txt"]) as (run, a, b):
        for action, label, text in (
            ("iX<Esc>", "a.txt", "Xabc"),
            (":bn", "b.txt", "other"),
            ("iY<Esc>", "b.txt", "Yother"),
            (":bp", "a.txt", "Xabc"),
            ("u", "a.txt", "abc"),
        ):
            step(run, action)
            wait(run, lambda s: label in s[-2] and s[0].strip() == "1 " + text)
        for shortcut in (":q", "ctrl-q"):
            if shortcut == ":q":
                step(run, shortcut)
            else:
                run("send-keys", "-t", "pilot", "C-q")
            wait(run, lambda s: "unwritten" in s[-1].lower())
        step(run, ":bn")
        wait(run, lambda s: "Yother" in s[0])
        step(run, "u")
        wait(run, lambda s: "[+]" not in s[-2] and s[0].strip() == "1 other")
        expect(
            a.read_text() == "abc\ndef\n" and b.read_text() == "other\n", "unexpected disk mutation"
        )
        results.extend(["buffer-local undo", "hidden dirty protection"])
    with editing(program) as (run, a, b):
        step(run, ":vsplit b.txt")
        wait(run, lambda s: "other" in s[0] and "│" in s[0])
        step(run, "iY<Esc>")
        wait(run, lambda s: "Yother" in s[0])
        run("send-keys", "-t", "pilot", "C-w", "w")
        wait(run, lambda s: "a.txt" in s[-2] and "[1/2]" in s[-2])
        step(run, "iX<Esc>")
        wait(run, lambda s: "Xabc" in s[0] and "Yother" in s[0])
        step(run, ":w")
        wait(run, lambda s: "[+]" not in s[-2])
        expect(a.read_text() == "Xabc\ndef\n" and b.read_text() == "other\n", "saved wrong pane")
        step(run, ":close")
        wait(run, lambda s: "│" not in s[0] and "Yother" in s[0] and "[+]" in s[-2])
        step(run, ":w")
        wait(run, lambda s: "[+]" not in s[-2])
        expect(b.read_text() == "Yother\n", "surviving pane lost edits")
        results.append("two-buffer split, focus, close and save")
    with editing(
        program,
        settings='relative_line_numbers = true\ntheme = "red-light.json"\ntabstop=8\nshiftwidth=2\nsofttabstop=2\nexpandtab=true',
    ) as (run, a, b):
        expect(rows(run)[1].strip() == "1 def", "relative numbers")
        expect("48;2;250;248;247" in rows(run, True)[0], "light theme")
        step(run, "i")
        wait(run, lambda s: "INSERT" in s[-2])
        run("send-keys", "-t", "pilot", "Tab", "Escape")
        wait(run, lambda s: "NORMAL" in s[-2] and "[+]" in s[-2])
        step(run, ":w")
        wait(run, lambda s: "[+]" not in s[-2])
        expect(a.read_bytes() == b"  abc\ndef\n", "softtabstop")
        results.extend(["relative numbers", "light palette", "soft tab"])
    return results


if __name__ == "__main__":
    fixed()
    data = json.loads((WORK / "verified.json").read_bytes())
    verify_binaries(data)
    report = {}
    for mode in ("debug", "release", "asan"):
        report[mode] = {"cli": cli(binary(mode)), "guards": guard_checks(binary(mode))}
        print(
            mode,
            len(report[mode]["cli"]),
            "command lines,",
            len(report[mode]["guards"]),
            "checks",
            flush=True,
        )
    verify_binaries(data)
    (WORK / "smoke.json").write_text(json.dumps(report, indent=2) + "\n")
