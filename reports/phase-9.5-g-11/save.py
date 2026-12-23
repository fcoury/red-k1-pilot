"""Check the edited bytes after saving with a visible inlay and after undo."""

from pathlib import Path
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g11"))
from verify_hints import WORK, host, verify, fixed
from reference_hints import install, launch, ready, request, respond, send, wait, command, end
from cases_hints import case, hint


def check(exe, worker):
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        root = Path(directory)
        sample = root / "sample.rs"
        cfg, _, args = install(root, case("save", [], doc="let n = 12;\n"), worker)
        with launch(exe, root, [*args, sample.name], settings=cfg) as run:
            ready(root, run, worker)

            def draw(number, label):
                request(root, run, number)
                respond(root, number, result=[hint(label, 0, 5)])
                wait(run, lambda s: f"=> {label}" in s[0])

            def save(expected):
                command(run, "w")
                wait(run, lambda s: "Written" in s[-1] and "[+]" not in s[-2])
                assert sample.read_bytes() == expected

            draw(0, "i32")
            send(run, "$i.5<Esc>")
            draw(1, "f64")
            save(b"let n = 12.5;\n")
            send(run, "u")
            draw(2, "i32")
            save(b"let n = 12;\n")
            end(run, "q")


if __name__ == "__main__":
    fixed()
    receipt = json.loads((WORK / "verified.json").read_bytes())
    verify(receipt)
    for mode in host.MODES:
        check(host.program(mode), host.worker(mode))
        print(mode, "saved exact edited and undone bytes", flush=True)
    verify(receipt)
