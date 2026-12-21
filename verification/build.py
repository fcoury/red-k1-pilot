"""Build the pristine CLI and a separately instrumented copy at the same Git pin."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REF = ROOT / "reference"
WORK = ROOT / ".work"
PROBE = WORK / "observed"
PIN = "705bf1bd203f49d99aeedd9468bad19a1ffa54bd"
LOCK = "f52fc31b3e8d99b00adf13c0543c849345d42b450736f519623e20f788b332e8"
MODES = ("debug", "release")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", "-C", REF, *args]).decode().strip()


def check_source():
    if git("rev-parse", "HEAD") != PIN or git("status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("reference must be a clean checkout of " + PIN)
    if digest((REF / "Cargo.lock").read_bytes()) != LOCK:
        raise RuntimeError("unexpected reference lock file")


def write_changed(path, data):
    if not path.exists() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def observe():
    # Compile outside the linked worktree. Only copy tracked inputs.
    for rel in git("ls-files", "-z").split("\0"):
        if rel and rel != "src/editor.rs":
            write_changed(PROBE / rel, (REF / rel).read_bytes())
    editor = (REF / "src/editor.rs").read_text()
    # Observe actual dispatch and publication, without replacing any decision.
    hooks = [
        (
            "            let processed = self\n                .editor\n                .process_editor_event(",
            '            if let Event::Paste(text) = &event { pilot::record(serde_json::json!({"assembled":text})); }\n',
        ),
        (
            "                if text.is_empty() {\n                    return Ok(None);\n                }\n\n                if self.current_dialog.is_some()",
            '                pilot::record(serde_json::json!({"normalized":&text}));\n',
        ),
        (
            "        self.lsp_coordinator.record_notified_revision(id, revision);",
            '        pilot::record(serde_json::json!({"buffer:changed":revision}));\n',
        ),
        (
            "            self.lsp.did_change_edits(file, change).await?;",
            '            pilot::record(serde_json::json!({"didChange":source.revision()}));\n',
        ),
        (
            "            self.lsp.did_change(file, source.contents()).await?;",
            '            pilot::record(serde_json::json!({"didChange":source.revision()}));\n',
        ),
    ]
    for marker, hook in hooks:
        if editor.count(marker) != 1:
            raise RuntimeError(f"ambiguous probe location {marker!r}")
        editor = editor.replace(marker, hook + marker)
    write_changed(PROBE / "src/editor.rs", (editor + '\ninclude!("observe.rs.inc");\n').encode())
    write_changed(PROBE / "src/observe.rs.inc", (HERE / "observe.rs").read_bytes())
    main = (REF / "src/main.rs").read_text()
    limit = next(
        line for line in main.splitlines() if line.startswith("const DETACHED_PASTE_CHUNK_BYTES:")
    )
    start = main.index("async fn send_detached_paste<S>(")
    end = main.index("\n}\n", start) + 3
    write_changed(PROBE / "src/bin/sender.rs.inc", (limit + "\n" + main[start:end]).encode())
    write_changed(PROBE / "src/bin/pilot-probe.rs", (HERE / "probe.rs").read_bytes())


def build():
    check_source()
    observe()
    env = os.environ.copy()
    env.pop("NO_COLOR", None)
    env.update(RUSTC_WRAPPER="")
    for mode in MODES:
        for source, binary in [(REF, "red"), (PROBE, "pilot-probe")]:
            # These two packages have identical names, versions and relative
            # source paths. Cargo can otherwise link the wrong cached library.
            target = WORK / f"target-{binary}"
            env["CARGO_TARGET_DIR"] = str(target)
            cmd = [
                "cargo",
                "build",
                "--locked",
                "--manifest-path",
                str(source / "Cargo.toml"),
                "-p",
                "red",
                "--bin",
                binary,
            ]
            if mode == "release":
                cmd.append("--release")
            subprocess.run(cmd, cwd=ROOT, env=env, check=True)
            dest = WORK / "bin" / mode / binary
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copy2(target / mode / binary, dest)
    check_source()


if __name__ == "__main__":
    build()
