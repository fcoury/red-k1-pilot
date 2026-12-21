"""Open the K1 screen in a temporary terminal view. All edits stay in memory."""

import argparse
import codecs
from contextlib import contextmanager
from functools import lru_cache
from itertools import groupby
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import tempfile
import termios
import tty

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import WORK
from harness import (
    WORD,
    NONE,
    VERTICAL,
    HORIZONTAL,
    FOCUS,
    start,
    header,
    cells,
    read_frame,
    resize,
)

BINARY = WORK / "release/screen"
CSI = "\x1b["
END = b"\x1b[?2026l"
OPEN = b"\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J"
CLOSE = b"\x1b[0m\x1b[?7h\x1b[0 q\x1b[?25h\x1b[?1049l"


def notebook(helix):
    commands = (
        "v then l     Extend the selection\n"
        "d            Delete the selection\n"
        "u / U        Undo / redo\n"
        if helix
        else "2w           Move two words forward\n"
        "dw then .    Delete a word and repeat\n"
        "u / Ctrl-R   Undo / redo\n"
        "Ctrl-W v     Split left and right\n"
        "Ctrl-W s     Split top and bottom\n"
        "Ctrl-W w     Switch views\n"
    )
    return (
        "Red in K1\n"
        "\n"
        "Edit these notes in memory. Ctrl-Q exits.\n"
        "\n"
        "h j k l      Move around\n"
        "i / Esc      Enter and leave Insert mode\n" + commands + "\n"
        "Practice line\n"
        "one two three four five six seven\n"
        "\n"
        "Unicode\n"
        "cafe\u0301    東京    São Paulo    👋\n"
        "\n"
        "Scroll down for more space.\n\n" + "".join(f"Note {n:02}    \n" for n in range(1, 61))
    )


@lru_cache(maxsize=128)
def sgr(style):
    fg, bg, bits = style
    codes = ["0"]
    for bit, code in [(1, "1"), (2, "3"), (4, "4")]:
        if bits & bit:
            codes.append(code)
    for channel, color in ((38, fg), (48, bg)):
        if color != NONE:
            codes.append(f"{channel};2;{color>>16};{(color>>8)&255};{color&255}")
    return CSI + ";".join(codes) + "m"


def paint_row(y, row):
    # Establish every cell's background first. Position each Unicode grapheme
    # absolutely so a wide glyph uses its reserved cell exactly once.
    out = [f"{CSI}{y+1};1H"]
    glyphs = []
    x = 0
    for style, group in groupby(row, key=lambda c: c[:3]):
        code = sgr(style)
        out.append(code)
        for _, _, _, text in group:
            if len(text) == 1 and " " <= text <= "~":
                out.append(text)
            else:
                out.append(" ")
                if text:
                    safe = "�" if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in text) else text
                    glyphs.append(f"{CSI}{y+1};{x+1}H{code}{safe}")
            x += 1
    return "".join(out + glyphs)


def paint(frame, previous=None):
    w, h, *_, x, y = header(frame)
    rows = cells(frame)
    chunks = [CSI + "?2026h", CSI + "?25l"]
    if previous is None or len(previous) != h or len(previous[0]) != w:
        chunks.append(CSI + "0m" + CSI + "2J")
        previous = None
    for index, row in enumerate(rows):
        if previous is None or row != previous[index]:
            chunks.append(paint_row(index, row))
    # Red paints its own block cursor. Vim Insert needs the terminal caret.
    label = "".join(c[3] for c in rows[-2][:8]).strip()
    inserting = label == "INSERT" or label.startswith("INS ")
    chunks.append(f"{CSI}0m{CSI}{y+1};{x+1}H")
    if label == "INSERT":
        chunks.append(CSI + "6 q" + CSI + "?25h")
    return "".join(chunks).encode() + END, rows, inserting


@contextmanager
def screen(w, h, model, text):
    if not BINARY.is_file():
        raise SystemExit("Build the screen first with python3 -B phase6/check.py")
    with tempfile.TemporaryDirectory(dir=WORK) as root:
        env = dict(HOME=root, TMPDIR=root, PATH="/usr/bin:/bin", LANG="en_US.UTF-8")
        proc = subprocess.Popen(
            [BINARY], cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE
        )
        try:
            proc.stdin.write(WORD.pack(1) + start(w, h, model, text))
            proc.stdin.flush()
            yield proc
            proc.stdin.write(WORD.pack(0))
            proc.stdin.close()
            if proc.wait(timeout=3):
                raise RuntimeError(f"K1 stopped with status {proc.returncode}")
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=3)
            proc.stdout.close()
            proc.stdin.close()


def dimensions():
    w, h = os.get_terminal_size()
    if w < 48 or h < 10:
        return None
    return min(w, 240), min(h, 100)


def output(data):
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def terminal_keys(data, decoder):
    # Keep the A in an up-arrow sequence from entering Vim append mode.
    # Escape alone is a key, so wait briefly only for incomplete sequences.
    if (
        data.endswith((b"\x1b", b"\x1b[", b"\x1bO"))
        and select.select([sys.stdin], [], [], 0.012)[0]
    ):
        data += os.read(sys.stdin.fileno(), 256)
    for token in re.findall(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|O.)|.", decoder.decode(data), re.S):
        yield token


def interact(proc, size, helix):
    previous = None
    pending = False
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    n = 0

    def update(event=None):
        nonlocal previous, n
        if event is not None:
            proc.stdin.write(WORD.pack(event))
            proc.stdin.flush()
            n += 1
        data, previous, inserting = paint(read_frame(proc.stdout), previous)
        output(data)
        return inserting

    inserting = update()
    paused = False
    while n < 4096:
        current = dimensions()
        if current is None:
            if not paused:
                output(b"\x1b[0m\x1b[2J\x1b[HResize to 48 x 10 or press Ctrl-Q")
                paused = True
                previous = None
        elif current != size or paused:
            size = current
            paused = False
            inserting = update(resize(*size))
            if n == 4096:
                break
        if not select.select([sys.stdin], [], [], 0.08)[0]:
            continue
        data = os.read(sys.stdin.fileno(), 256)
        if not data:
            return
        for ch in terminal_keys(data, decoder):
            if ch in ("\x11", "\x03"):
                return
            if paused:
                continue
            if len(ch) > 1:
                if inserting or ch[-1] not in "ABCD":
                    continue
                ch = {"A": "k", "B": "j", "C": "l", "D": "h"}[ch[-1]]
            if pending:
                pending = False
                event = {"v": VERTICAL, "s": HORIZONTAL, "w": FOCUS}.get(ch)
                if event is None:
                    continue
            elif ch == "\x17" and not inserting and not helix:
                pending = True
                continue
            elif ch in ("\x7f", "\x08"):
                event = 8
            elif ch in ("\r", "\n"):
                event = 13
            elif ch in ("\x1b", "\x12") or ord(ch) >= 32 and not 127 <= ord(ch) <= 159:
                event = ord(ch)
            else:
                continue
            inserting = update(event)
            if n == 4096:
                break
    return "Preview ended at 4,096 events."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helix", action="store_true")
    parser.add_argument(
        "--wrap", action="store_true", help="wrap long lines instead of horizontal scrolling"
    )
    parser.add_argument("--text", help="start with literal text instead of the practice notes")
    opts = parser.parse_args()
    text = opts.text if opts.text is not None else notebook(opts.helix)
    if len(text.encode()) > 65536:
        parser.error("initial text must fit in 65,536 bytes")
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        parser.error("open this preview in a terminal")
    size = dimensions()
    if size is None:
        parser.error("the terminal must be at least 48 columns by 10 rows")

    def stop(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    saved = termios.tcgetattr(sys.stdin)
    try:
        with screen(*size, int(opts.helix) + 2 * opts.wrap, text) as proc:
            tty.setraw(sys.stdin)
            try:
                output(OPEN)
                message = interact(proc, size, opts.helix)
            finally:
                # Discard unread raw keys before returning control to the shell.
                termios.tcsetattr(sys.stdin, termios.TCSAFLUSH, saved)
                output(CLOSE)
    except (ValueError, BrokenPipeError, RuntimeError) as error:
        raise SystemExit(f"Screen preview stopped: {error}") from error
    if message:
        print(message)


if __name__ == "__main__":
    main()
