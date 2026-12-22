"""Adversarial terminal tests of agent ownership, permission and file lifetimes."""

from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_f import (
    HERE,
    ROOT,
    WORK,
    DOC,
    host,
    provider,
    records,
    grants,
    launch,
    start,
    command,
    invoke,
    require,
    expect,
    showing,
    keys,
    rows,
    send,
    wait,
    end,
    verify,
    fixed,
    tool,
)
from reference_f import environment
from cases_f import call, read, write, edit, apply
from channel_f import WATCH

EXAMPLE = ROOT / "examples/agent"
TEXT = "draft 👋\nnext line\n"
READ = "Read doc.md?"
SAVE = "Save doc.md?"


def notice(run, value):
    return wait(run, lambda s: s[-1].strip() == value)


def approval(run, title):
    return wait(run, lambda s: showing(s, title) and any("› Cancel" in l for l in s))


def submit(run, text="run"):
    command(run, "ask " + text)


def done(run):
    return notice(run, "Agent: done")


def answers(root):
    return records(root, "answers")


def until(fn):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if fn():
            return
        time.sleep(0.01)
    raise RuntimeError("provider did not reach expected state")


def stopped(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    return False


def demo(exe, vm, root):
    script = EXAMPLE / "provider.py"
    args = [
        *grants(script),
        "--plugin-host",
        str(vm),
        "--plugin",
        str(EXAMPLE / "assistant.lua"),
        "--grant-agent",
        "assistant/AskLocal",
        DOC,
    ]
    with launch(exe, root, args) as run:
        start(run)
        notice(run, "Loaded assistant")
        submit(run, "hello")
        notice(run, "Agent: Local turn 1. Try read, edit or slow.")
        submit(run, "read")
        approval(run, READ)
        keys(run, ["y"])
        notice(run, "Agent: First line: draft 👋")
        submit(run, "edit")
        approval(run, READ)
        keys(run, ["y"])
        state = approval(run, SAVE)
        require("ready" in "".join(state), "missing write preview")
        keys(run, ["y"])
        state = notice(run, "Agent: Saved doc.md")
        require("ready" in state[0] and "[+]" not in state[-2], "uncommitted change")
        require((root / DOC).read_text() == TEXT.replace("draft", "ready"), "incorrect save")
        send(run, "u")
        wait(run, lambda s: "draft" in s[0] and "[+]" in s[-2])
        expect(run, "w", "Written")
        expect(run, "agent-reset", "Agent reset")
        command(run, "AskLocal")
        wait(run, lambda s: showing(s, "Local prompt"))
        keys(run, ["Enter"])
        notice(run, "Agent: Local turn 1. Try read, edit or slow.")
        expect(run, "ShowTurn", "completed | Local turn 1. Try read, edit or slow.")
        end(run)


def stream(exe, vm, root):
    peer = provider(root)
    with launch(exe, root, ["--agent-provider", str(peer), DOC]) as run:
        start(run)
        require(not records(root, "launch"), "eager launch")
        submit(run, "stream")
        notice(run, "Agent: hello")
        launch_info = records(root, "launch")[0]
        require(
            launch_info["cwd"] == "/"
            and not set(launch_info["env"]) & {"HOME", "XDG_CONFIG_HOME", "SSH_AUTH_SOCK", "USER"},
            "unexpected provider context",
        )
        require(
            records(root, "host") == [dict(op="prompt", session=1, turn=1, text="stream")],
            "extra context",
        )
        expect(run, "ask again", "Agent busy")
        (root / "stream.release").touch()
        notice(run, "Agent: hello snow 雪")
        expect(run, "agent-last", "Agent: hello snow 雪")
        submit(run, "follow")
        notice(run, "Agent: turn 2")
        prompts = records(root, "host")
        require(
            len(prompts) == 2
            and prompts[1]["session"] == prompts[0]["session"]
            and prompts[1]["turn"] != prompts[0]["turn"],
            "turn identity lost",
        )
        expect(run, "agent-reset", "Agent reset")
        until(lambda: stopped(launch_info["pid"]))
        submit(run, "follow")
        notice(run, "Agent: turn 1")
        require(records(root, "host")[-1]["session"] != prompts[0]["session"], "session reused")
        end(run)


def cancel(exe, vm, root):
    peer = provider(root)
    with launch(exe, root, ["--agent-provider", str(peer), DOC]) as run:
        start(run)
        for how in ("command", "key", "revoke"):
            submit(run, "idle")
            notice(run, "Agent: waiting")
            pid = records(root, "launch")[-1]["pid"]
            send(run, "iX<Esc>")
            wait(run, lambda s: "Xdraft" in s[0] and "[+]" in s[-2])
            send(run, "u")
            wait(run, lambda s: "draft" in s[0] and "[+]" not in s[-2])
            if how == "key":
                keys(run, ["Escape"])
                notice(run, "Agent cancelled")
            elif how == "command":
                expect(run, "agent-stop", "Agent cancelled")
            else:
                expect(run, "agent-revoke", "Agent revoked")
            until(lambda: stopped(pid))
        expect(run, "ask again", "Agent disabled")
        require(len(records(root, "launch")) == 3, "restarted after revocation")
        require(not answers(root), "unsolicited file data")
        end(run)


def approval_denial(exe, vm, root):
    peer = provider(root, [read()])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        run("set-buffer", "y")
        run("paste-buffer", "-p", "-t", "pilot")
        require(showing(rows(run), READ) and not answers(root), "paste approved a read")
        keys(run, ["Enter"])
        done(run)
        reply = answers(root)[0]
        require(
            not reply["ok"] and reply["error"] == "declined" and "value" not in reply,
            "declined read",
        )
        require("draft" not in (root / "host.jsonl").read_text(), "leaked text")
        end(run)


def write_denial(exe, vm, root):
    peer = provider(root, [read(), write("replacement\n")])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        state = approval(run, SAVE)
        require("replacement" in "".join(state), "missing preview")
        keys(run, ["Enter"])
        state = done(run)
        require("draft" in state[0] and "[+]" not in state[-2], "decline changed buffer")
        require(answers(root)[1]["error"] == "declined", "decline not reported")
        end(run)


def dirty(exe, vm, root):
    peer = provider(root, [read(), write("replaced\n", 1)])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        send(run, "iX<Esc>")
        wait(run, lambda s: "Xdraft" in s[0] and "[+]" in s[-2])
        submit(run)
        state = approval(run, READ)
        require("unsaved" in "".join(state).lower(), "missing unsaved indicator")
        keys(run, ["y"])
        state = done(run)
        first, second = answers(root)
        require(first["value"]["content"] == "X" + TEXT, "stale disk read")
        require(not second["ok"] and second["error"] in ("dirty", "stale"), "write over dirty text")
        require("Xdraft" in state[0] and "[+]" in state[-2], "human edit lost")
        end(run)


def stale(exe, vm, root, how):
    peer = provider(root, [read(), dict(write("replace\n"), gate="change")])
    (root / "second.txt").write_text("second\n")
    with launch(exe, root, [*grants(peer), DOC, "second.txt"]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        until(lambda: (root / "change.ready").is_file())
        if how == "switch":
            command(run, "bn")
            wait(run, lambda s: "second.txt" in s[-2])
            command(run, "bp")
            wait(run, lambda s: "doc.md" in s[-2])
        elif how == "reload":
            command(run, "e!")
            wait(run, lambda s: not s[-1].strip() and "doc.md" in s[-2])
        else:
            send(run, "iX<Esc>")
            wait(run, lambda s: "Xdraft" in s[0])
        (root / "change.release").touch()
        done(run)
        require(answers(root)[1].get("error") in ("stale", "dirty"), "invalid approval reused")
        end(run)
    require((root / "second.txt").read_text() == "second\n", "inactive buffer changed")


def external(exe, vm, root):
    peer = provider(root, [read(), write("agent\n")])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        approval(run, SAVE)
        (root / DOC).write_text("external\n")
        keys(run, ["y"])
        state = done(run)
        require("draft" in state[0] and "[+]" not in state[-2], "edited before revalidation")
        require(answers(root)[1]["error"] == "conflict", "external conflict missing")
        end(run)
    require((root / DOC).read_text() == "external\n", "external bytes lost")


def denied(exe, vm, root):
    sets = [
        ([read()], [], {"denied"}),
        ([write("bad")], ["--agent-read", DOC, "--agent-write", DOC], {"denied", "stale"}),
        (
            [
                dict(
                    tool="read_file", arguments=dict(path="../doc.md", start_line=1, line_count=2)
                ),
                dict(tool="read_file", arguments=dict(path="other", start_line=1, line_count=2)),
                call("shell", command="ignored"),
            ],
            ["--agent-read", DOC],
            {"denied", "invalid"},
        ),
    ]
    for calls, flags, codes in sets:
        peer = provider(root, calls)
        previous = len(answers(root))
        with launch(exe, root, ["--agent-provider", str(peer), *flags, DOC]) as run:
            start(run)
            submit(run)
            done(run)
            replies = answers(root)[previous:]
            require(
                len(replies) == len(calls)
                and all(not a["ok"] and a["error"] in codes for a in replies),
                "ungranted access",
            )
            end(run)
    require("draft" not in (root / "host.jsonl").read_text(), "ungated file content")


def failed(exe, vm, root, mode):
    calls = [read()] if mode in ("early", "partial") else []
    peer = provider(root, calls)
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run, mode)
        wait(run, lambda s: "Agent failed" in s[-1] and not showing(s, READ))
        require(not answers(root), "answered a stale or bad tool call")
        (root / "scenario.json").write_text("{}")
        submit(run, "fragment")
        done(run)
        require(len(records(root, "launch")) == 2, "failed connection reused")
        end(run)


def invalid_grants(exe, vm, root):
    peer = provider(root)
    (root / "alias").symlink_to(root / DOC)
    (root / "secret.txt").write_text("private")
    (root / ".ignore").write_text("skip.txt\n")
    (root / "skip.txt").write_text("private")
    common = ["--agent-provider", str(peer)]
    for args in [
        ["--agent-read", DOC, DOC],
        ["--agent-provider", "relative", DOC],
        [*common, "--agent-write", DOC, DOC],
        [*common, "--agent-read", DOC, "--agent-write", "alias", DOC],
        [*common, "--agent-read", DOC, "--agent-read", DOC, DOC],
        [*common, "--grant-agent", "demo/Ask", DOC],
        *[
            [*common, "--agent-read", name, name]
            for name in ("alias", "secret.txt", "skip.txt", "../doc.md")
        ],
    ]:
        p = subprocess.run(
            [exe, *args],
            env=environment(root),
            cwd=root,
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=6,
        )
        require(
            p.returncode > 0 and b"Open Red K1 in a terminal" not in p.stderr,
            "bad startup grant accepted",
        )
    require(not records(root, "launch"), "provider started during validation")


def composer(exe, vm, root):
    peer = provider(root)
    with launch(exe, root, ["--agent-provider", str(peer), DOC]) as run:
        start(run)
        command(run, "ask")
        wait(run, lambda s: showing(s, "Ask agent"))
        send(run, "雪")
        keys(run, ["Escape", "Escape"])
        wait(run, lambda s: not showing(s, "Ask agent"))
        require(not records(root, "launch"), "cancelled draft was sent")
        command(run, "ask")
        wait(run, lambda s: showing(s, "Ask agent"))
        send(run, "hello 雪")
        keys(run, ["Enter"])
        done(run)
        require(records(root, "host")[0]["text"] == "hello 雪", "wrong prompt text")
        end(run)


def attribution(exe, vm, root):
    peer = provider(root, [read(), apply(edit(0, 5, "ready"), edit(0, 4, "last", 1))])
    (root / "audit.lua").write_text("""local r=require("red")
r.command{name="Audit",run=function(ctx)
  local result=ctx.documents.history()
  local entry=result.entries[1]
  local origin=entry.origin
  local _,err=ctx.documents.undo{transaction_id=entry.transaction_id}
  ctx.ui.message(result.total.."/"..origin.kind.."/"..origin.session_id.."/"..origin.turn_id.."/"..type(err))
end}
""")
    with launch(
        exe,
        root,
        [
            *grants(peer),
            "--plugin-host",
            str(vm),
            "--plugin",
            "audit.lua",
            "--grant-workspace",
            "audit/Audit",
            DOC,
        ],
    ) as run:
        start(run)
        notice(run, "Loaded audit")
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        approval(run, SAVE)
        keys(run, ["y"])
        done(run)
        require((root / DOC).read_text() == "ready 👋\nlast line\n", "wrong composite save")
        expect(run, "Audit", "1/agent/1/1/table")
        send(run, "u")
        wait(run, lambda s: "draft" in s[0] and "next line" in s[1] and "[+]" in s[-2])
        expect(run, "w", "Written")
        end(run)


def plugins(exe, vm, root):
    peer = provider(root)
    control = """red.command{name="Ask",run=function(ctx)
  local _,err=ctx.agent.submit("follow","private transcript")
  if err then ctx.ui.message(err.message) end
end}
red.command{name="Idle",run=function(ctx)return ctx.agent.submit("idle","")end}
red.command{name="Wrong",run=function(ctx)
  local _,err=ctx.agent.stop()
  ctx.ui.message(err and err.message or "stopped")
end}
"""
    (root / "owner.lua").write_text(WATCH + control)
    (root / "other.lua").write_text(
        WATCH.replace('"Report"', '"Other"')
        + control.replace('"Ask"', '"Intrude"')
        .replace('"Idle"', '"IdleOther"')
        .replace('"Wrong"', '"Steal"')
    )
    args = [
        "--agent-provider",
        str(peer),
        "--plugin-host",
        str(vm),
        "--plugin",
        "owner.lua",
        "--plugin",
        "other.lua",
        "--grant-agent",
        "owner/Ask",
        "--grant-agent",
        "owner/Idle",
        "--grant-agent",
        "other/Steal",
        "--grant-workspace",
        "other/Intrude",
        DOC,
    ]
    with launch(exe, root, args) as run:
        start(run)
        notice(run, "Loaded other")
        expect(run, "Intrude", "Agent access denied")
        require(not records(root, "launch"), "workspace grant started provider")
        command(run, "Ask")
        notice(run, "Agent: turn 1")
        expect(run, "Report", "[S1/T1+turn 1=turn 1/completed]")
        expect(run, "Other", "[]")
        require(
            "private transcript" not in (root / "host.jsonl").read_text(),
            "forwarded plugin transcript",
        )
        command(run, "Idle")
        notice(run, "Agent: waiting")
        pid = records(root, "launch")[0]["pid"]
        expect(run, "Wrong", "Agent access denied")
        expect(run, "Steal", "Agent access denied")
        require(not stopped(pid), "other owner stopped turn")
        expect(run, "plugin-reload owner", "Loaded owner")
        until(lambda: stopped(pid))
        expect(run, "Report", "[]")
        command(run, "Idle")
        notice(run, "Agent: waiting")
        pid = records(root, "launch")[-1]["pid"]
        expect(run, "plugin-unload owner", "Unloaded owner")
        until(lambda: stopped(pid))
        expect(run, "Other", "[]")
        end(run)


def grace(exe, vm, root):
    peer = provider(root, [read()])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        run("resize-window", "-t", "pilot", "-x", "48", "-y", "10")
        wait(run, lambda s: len(s) == 10 and showing(s, READ))
        require(not answers(root), "resize accepted")
        keys(run, ["Escape"])
        done(run)
        require(answers(root)[0].get("error") == "declined", "Escape disclosed content")
        end(run)


def review_pages(exe, vm, root):
    proposal = "start-" + "0123456789" * 8 + "-finish"
    peer = provider(root, [read(), write(proposal), write("retry")])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        state = approval(run, SAVE)
        require("start-" in "".join(state) and "Page 1/" in "".join(state), "missing preview")
        for _ in range(4):
            keys(run, ["Right"])
        wait(run, lambda s: "finish" in "".join(s))
        keys(run, ["n"])
        done(run)
        require(
            [r.get("error") for r in answers(root)] == [None, "declined", "declined"],
            "repeated denied write",
        )
        end(run)


def read_only(exe, vm, root):
    peer = provider(root, [read(), write("not allowed")])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        approval(run, SAVE)
        (root / DOC).chmod(0o444)
        keys(run, ["y"])
        state = done(run)
        require(
            answers(root)[1]["error"] == "denied" and "[+]" not in state[-2], "read-only preflight"
        )
        end(run)


def withheld_write(exe, vm, root):
    peer = provider(root, [read(), write("no write grant")])
    with launch(exe, root, [*grants(peer, False), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        done(run)
        require(answers(root)[1]["error"] == "denied", "read granted write")
        end(run)


def quit_pending(exe, vm, root):
    peer = provider(root, [read(), write("quit")])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        approval(run, SAVE)
        pid = records(root, "launch")[0]["pid"]
        run("send-keys", "-t", "pilot", "C-q")
        until(
            lambda: run(
                "display-message", "-p", "-t", "pilot", "#{pane_dead} #{pane_dead_status}"
            ).strip()
            == "1 0"
        )
        until(lambda: stopped(pid))
        require(len(answers(root)) == 1, "answered after quit")


def lost_provider(exe, vm, root):
    peer = provider(root, [read(), write("must not be saved")])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run, "lost")
        approval(run, READ)
        keys(run, ["y"])
        until(lambda: records(root, "helper"))
        wait(run, lambda s: "Agent failed" in s[-1] and not showing(s, SAVE))
        until(lambda: stopped(records(root, "helper")[0]["pid"]))
        require(len(answers(root)) == 1, "provider lost before save")
        end(run)


def protected(exe, vm, root):
    for name in ("red.toml", "RED.toml"):
        (root / name).write_text("safe")
        calls = [
            dict(tool="read_file", arguments=dict(path=name)),
            dict(
                tool="write_file", arguments=dict(path=name, content="unsafe", expected_revision=0)
            ),
        ]
        peer = provider(root, calls)
        with launch(
            exe,
            root,
            ["--agent-provider", str(peer), "--agent-read", name, "--agent-write", name, name],
        ) as run:
            start(run)
            submit(run)
            approval(run, "Read " + name + "?")
            keys(run, ["y"])
            done(run)
            require(answers(root)[-1].get("error") == "denied", "control file writable")
            end(run)
        require((root / name).read_text() == "safe", "changed control file")
    for rule in ("**/*.md", "**/doc.md", "/**/*.md"):
        (root / ".gitignore").write_text(rule + "\n")
        p = subprocess.run(
            [exe, *grants(peer), DOC],
            cwd=root,
            env=environment(root),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=6,
        )
        require(p.returncode > 0 and b"Invalid agent file" in p.stderr, "globstar bypass")


def cursor(exe, vm, root):
    doc = root / DOC
    doc.write_text("".join(f"line {i} text\n" for i in range(40)))
    peer = provider(
        root, [read(), apply(edit(0, 0, "/// doc\n/// more\n", 2), edit(5, 7, "thirty", 30))]
    )
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        send(run, "j" * 25 + "l" * 8)
        state = wait(run, lambda s: "26:9" in s[-2])
        before = next(i for i, l in enumerate(state) if "line 25 text" in l)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        approval(run, SAVE)
        keys(run, ["y"])
        state = done(run)
        require(
            "28:9" in state[-2] and "line 25 text" in state[before], "cursor or viewport slipped"
        )
        send(run, "u")
        wait(run, lambda s: "26:9" in s[-2] and "line 25 text" in s[before])
        end(run)
    require(doc.read_text().splitlines()[27] == "line 25 text", "disk line shifted incorrectly")
    doc.write_text(TEXT)


def inspect_in_flight(exe, vm, root):
    peer = provider(root, [read(), dict(write("new"), gate="decision")])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["y"])
        until(lambda: (root / "decision.ready").is_file())
        expect(run, "ask again", "Agent busy")
        expect(run, "agent-last", "No agent message")
        send(run, ":")
        notice(run, ":")
        keys(run, ["Escape"])
        wait(run, lambda s: s[-1].strip() == "")
        (root / "decision.release").touch()
        approval(run, SAVE)
        keys(run, ["n"])
        done(run)
        require(
            answers(root)[1].get("error") == "declined",
            "command line invalidated an unchanged document",
        )
        end(run)


def ignored_late(exe, vm, root):
    peer = provider(root, [read()])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        (root / ".gitignore").write_text("**/*.md\n")
        keys(run, ["y"])
        done(run)
        require(answers(root)[0].get("error") == "denied", "ignore change leaked file contents")
        end(run)


def repeated_tool(exe, vm, root):
    peer = provider(root, [read(), read()])
    with launch(exe, root, [*grants(peer), DOC]) as run:
        start(run)
        submit(run)
        approval(run, READ)
        keys(run, ["Escape"])
        done(run)
        require(
            [r.get("error") for r in answers(root)] == ["declined", "declined"],
            "repeated refused read",
        )
        end(run)


def plugin_control(exe, vm, root):
    peer = provider(root)
    body = WATCH + """
local function control(name,action)
  red.command{name=name,run=function(ctx)
    local _,err=action(ctx.agent)
    ctx.ui.message(err and err.message or "accepted")
  end}
end
control("Start",function(a)return a.submit("follow","")end)
control("Next",function(a)return a.prompt("1","follow")end)
control("Wait",function(a)return a.prompt("1","idle")end)
control("Stop",function(a)return a.stop()end)
control("Cancel",function(a)return a.cancel("1")end)
control("Reset",function(a)return a.reset(false)end)
control("Close",function(a)return a.close_session("1")end)
"""
    (root / "ctl.lua").write_text(body)
    flags = ["--agent-provider", str(peer), "--plugin-host", str(vm), "--plugin", "ctl.lua"]
    for name in ["Start", "Next", "Wait", "Stop", "Cancel", "Reset", "Close"]:
        flags += ["--grant-agent", "ctl/" + name]
    with launch(exe, root, [*flags, DOC]) as run:
        start(run)
        notice(run, "Loaded ctl")
        command(run, "Start")
        notice(run, "Agent: turn 1")
        command(run, "Next")
        notice(run, "Agent: turn 2")
        command(run, "Wait")
        notice(run, "Agent: waiting")
        pid = records(root, "launch")[-1]["pid"]
        expect(run, "Cancel", "accepted")
        until(lambda: stopped(pid))
        expect(run, "Next", "Unknown agent session")
        command(run, "Start")
        notice(run, "Agent: turn 1")
        expect(run, "Close", "Unknown agent session")
        expect(run, "Reset", "accepted")
        expect(run, "Stop", "No active agent turn")
        end(run)


CHECKS = [
    inspect_in_flight,
    ignored_late,
    repeated_tool,
    plugin_control,
    lost_provider,
    protected,
    cursor,
    demo,
    stream,
    cancel,
    approval_denial,
    write_denial,
    dirty,
    external,
    denied,
    invalid_grants,
    composer,
    attribution,
    plugins,
    grace,
    review_pages,
    read_only,
    withheld_write,
    quit_pending,
]
STALE = ["switch", "reload", "edit"]
FAULTS = [
    "wrong-session",
    "wrong-turn",
    "bad-call",
    "duplicate",
    "extra",
    "duplicate-accepted",
    "unsolicited",
    "overflow",
    "drop",
    "error",
    "broken",
    "early",
    "partial",
]


def check(fn, exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / DOC).write_text(TEXT)
        if fn in STALE:
            stale(exe, vm, root, fn)
        elif fn in FAULTS:
            failed(exe, vm, root, fn)
        else:
            fn(exe, vm, root)
        expected = "external\n" if fn == external else TEXT
        require((root / DOC).read_bytes() == expected.encode(), "document changed")


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    report = {}
    for mode in host.MODES:
        names = []
        for fn in [*CHECKS, *STALE, *FAULTS]:
            check(fn, host.program(mode), host.worker(mode))
            names.append(fn if isinstance(fn, str) else fn.__name__)
        print(mode, len(names), "provider integration checks passed", flush=True)
        report[mode] = names
    verify(info)
    (WORK / "live.json").write_text(json.dumps(report, indent=2) + "\n")
