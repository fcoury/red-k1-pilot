"""Check the small set of module boundaries that the pinned K1 compiler cannot enforce."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "migration"))
from layers import SOURCE, DRIVERS
from phase65.validate import modules


def violations():
    for path in modules():
        if not path.is_relative_to(SOURCE):
            continue
        relative = path.relative_to(SOURCE)
        # The Phase 7 executable owns host I/O. Keep the core independent
        # of the POSIX port and the trial framing.
        if relative.parts[0] in ("cli", "platform", "main.k1"):
            continue
        code = re.sub(r"//[^\n]*", "", path.read_text())
        if (
            re.search(
                r"\bfn main\(|\b(?:STDIN|STDOUT|MAX_KEYS)\b|\b(?:redhost|wire|std/fd|std/process)/?",
                code,
            )
            and path.name != "build.k1"
        ):
            yield f"{relative} depends on a host or driver"
        if relative.parts[0] in ("storage", "history", "text", "paste"):
            continue
        if path.name == "tests.k1":
            continue
        if relative.parts[0] == "ui":
            if re.search(
                r"\b(?:editor|file-buffer|session|history|document)\b|ns for (?!grid\b|display\b)",
                code,
            ):
                yield f"{relative} reaches back into a mutable owner"
        if ".document.replace(" in code or ".set-mark(" in code or ".marks.[" in code:
            yield f"{relative} bypasses the session or borrows a user mark"
        if ".session.replace(" in code and relative != Path("buffer.k1"):
            yield f"{relative} bypasses the file buffer"
    for driver in ("screen", "keyboard"):
        code = (DRIVERS / driver / "driver.k1").read_text()
        if ".update(" not in code:
            yield f"{driver} does not dispatch through editor.update"


if __name__ == "__main__":
    issues = list(violations())
    if issues:
        raise SystemExit("\n".join(issues))
    print("Verified core I/O, rendering, mutation, marks and driver boundaries")
