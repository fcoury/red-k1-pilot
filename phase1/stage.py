"""Generate the disposable hybrid Red host. Never edit the pinned tree or Phase 0 adapter."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "verification"))
import build
from build import MODES, WORK, check_source, write_changed

TRIAL = WORK / "phase1"
HOST = TRIAL / "host"

DISPATCH = """            let event = match event {
                crate::session_ipc::InputEvent::PasteChunk { text, final_chunk } => {
                    let opcode = if final_chunk { b'F' } else { b'C' };
                    let Some(raw) = self.pending_paste.input(opcode, &text)? else {
                        return Ok(self.snapshot(Some(self.revision)));
                    };
                    Event::Paste(raw)
                }
                crate::session_ipc::InputEvent::Paste { text } => {
                    let raw = self.pending_paste.input(b'P', &text)?
                        .ok_or_else(|| anyhow::anyhow!("missing plain paste"))?;
                    Event::Paste(raw)
                }
                event => {
                    let opcode = if matches!(event, crate::session_ipc::InputEvent::TerminalAppearance { .. }) {
                        b'A'
                    } else { b'R' };
                    self.pending_paste.interrupt(opcode)?;
                    detached_input_to_crossterm(event)
                }
            };
"""
SEND = """    let mut last = None;
    for event in red::paste_guest::Peer::split(&text)? {
        last = Some(client.input(event).await?);
    }
    last.ok_or_else(|| anyhow::anyhow!("missing paste event"))
}
"""


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"unexpected reference anchor: {old}")
    return text.replace(old, new)


def stage():
    # Regenerate the identical Phase 0 instrumentation in a separate scratch source.
    check_source()
    build.PROBE = TRIAL / "template"
    build.observe()
    src = build.PROBE / "src"
    for path in build.PROBE.rglob("*"):
        if not path.is_file() or path in (
            src / "lib.rs",
            src / "editor.rs",
            src / "main.rs",
            src / "bin/sender.rs.inc",
        ):
            continue
        write_changed(HOST / path.relative_to(build.PROBE), path.read_bytes())

    def put(rel, text):
        write_changed(HOST / "src" / rel, text.encode())

    put("paste_guest.rs", (HERE / "peer.rs").read_text())
    put("lib.rs", (src / "lib.rs").read_text() + "\npub mod paste_guest;\n")
    editor = (src / "editor.rs").read_text()
    editor = replace_once(
        editor, "pending_paste: String,", "pending_paste: crate::paste_guest::Peer,"
    )
    editor = replace_once(
        editor,
        "pending_paste: String::new(),",
        "pending_paste: crate::paste_guest::Peer::start()?,",
    )
    start = editor.index(
        "            let event = match event {", editor.index("    fn process_input(")
    )
    end = editor.index("            if let Event::Paste(text) = &event { pilot::record", start)
    editor = editor[:start] + DISPATCH + editor[end:]
    editor = replace_once(
        editor,
        "let text = crate::unicode_utils::normalize_newlines(text).into_owned();\n                pilot::record",
        "let text = crate::paste_guest::Peer::normalize(text)?;\n                pilot::record",
    )
    put("editor.rs", editor)

    sender = (src / "bin/sender.rs.inc").read_text()
    constant, original = sender.split("\n", 1)
    replacement = (
        original[: original.index("    if text.len() <= DETACHED_PASTE_CHUNK_BYTES")] + SEND
    )
    put("bin/sender.rs.inc", replacement)
    main = replace_once((src / "main.rs").read_text(), "#[cfg(unix)]\n" + constant + "\n", "")
    put("main.rs", replace_once(main, original, replacement))
    check_source()


def compile_host():
    stage()
    env = dict(os.environ, CARGO_TARGET_DIR=str(TRIAL / "target"), RUSTC_WRAPPER="")
    env.pop("NO_COLOR", None)
    for mode in MODES:
        cmd = [
            "cargo",
            "build",
            "--locked",
            "--manifest-path",
            str(HOST / "Cargo.toml"),
            "-p",
            "red",
            "--bin",
            "red",
            "--bin",
            "pilot-probe",
        ]
        if mode == "release":
            cmd.append("--release")
        subprocess.run(cmd, check=True, env=env)
        dest = TRIAL / "bin" / mode
        dest.mkdir(parents=True, exist_ok=True)
        for binary in ("red", "pilot-probe"):
            shutil.copy2(TRIAL / "target" / mode / binary, dest / binary)
    check_source()


if __name__ == "__main__":
    compile_host()
