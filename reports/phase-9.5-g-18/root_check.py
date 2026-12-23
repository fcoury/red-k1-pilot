"""Exercise the installed-platform root substitution guard before a new query."""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g18"))
from verify_find import WORK, fixed, host, verify
from reference_find import opened, command, send, capture, wait, dismiss, rows
from cases_find import case


def project(root, script, args):
    args.extend(["--root", "tree/project"])


def probe(program, vm):
    test = case(
        "redirect",
        files={
            "tree/project/hit.txt": "orchid31\n",
            "elsewhere/project/private.txt": "orchid31 blocked\n",
        },
    )
    with opened(program, test, vm, modify=project) as (root, run):
        command(run, "ProjectSearch")
        capture(run, "")
        send(run, "orchid31")
        assert capture(run, "orchid31")["items"] == [["hit.txt", ":1:1", "orchid31"]]
        dismiss(run)
        parent = root / "tree"
        saved = root / "saved"
        parent.rename(saved)
        try:
            parent.symlink_to(root / "elsewhere", target_is_directory=True)
            command(run, "ProjectSearch")
            capture(run, "")
            send(run, "orchid31")
            wait(run, lambda s: any("File access denied" in r for r in s))
            assert "blocked" not in str(rows(run))
            dismiss(run)
        finally:
            if parent.is_symlink():
                parent.unlink()
            saved.rename(parent)


if __name__ == "__main__":
    fixed()
    info = json.loads((WORK / "verified.json").read_bytes())
    verify(info)
    for mode in host.MODES:
        probe(host.program(mode), host.worker(mode))
        print(mode, "real directory accepted, replacement symlink denied", flush=True)
    verify(info)
