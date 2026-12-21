"""Independent witness checks. Matching two identical broken Rust runs is insufficient."""

from cases import CHUNK, INITIAL, LIMIT, MULTILINE
from compare import equal


def check_wire(case, result):
    rows = result["steps"]
    frames = [r for r in rows if r.get("type") == "connected"]
    equal(2, len(frames), "attachments")
    equal({"type": "stopped"}, rows[-1], "shutdown")
    equal(0, result["exit"], "exit")
    seen = [e for row in rows for e in row.get("effects", [])]
    if case == "clipboard":
        expected = [{"type": "clipboard_write", "final_chunk": True, "text": INITIAL}]
        equal(expected, rows[2]["effects"], "clipboard on second y")
        equal(expected, seen, "clipboard sent once")
        equal(INITIAL, result["disk"], "clipboard unchanged file")
        return
    equal([], seen, "no clipboard writes")
    equal(0 if case == "drop" else 1, sum(r.get("closed", False) for r in rows), "peer closures")
    restored = frames[1]["render"]
    first_line = restored["lines"][0]["text"]
    if "kept end" not in first_line or "discard" in first_line:
        raise AssertionError(f"incorrect reattach: {first_line!r}")
    # Every pending input receives a correlated response with no new rows.
    for row in rows[3 : rows.index(frames[1])]:
        if not row.get("closed"):
            equal([], row["render"]["lines"], "pending render")
            equal(rows[2]["render"]["revision"], row["render"]["revision"], "pending revision")
    equal("kept fresh end\n", result["disk"], "saved document")


def check_sender(text, rows):
    encoded = text.encode()
    offset = 0
    for i, row in enumerate(rows, 1):
        event = row["event"]
        data = event["text"].encode()
        equal(i, row["sequence"], "sequence")
        if len(encoded) <= CHUNK:
            equal("paste", event["kind"], "short event")
            equal(1, len(rows), "single paste")
        else:
            equal("paste_chunk", event["kind"], "large event")
            equal(i == len(rows), event["final_chunk"], "final flag")
            # Decode the maximal complete UTF-8 prefix at the byte limit.
            expected = encoded[offset : offset + CHUNK].decode("utf8", "ignore")
            equal(expected, event["text"], "chunk boundary")
        equal(data, encoded[offset : offset + len(data)], "sender bytes")
        offset += len(data)
    equal(len(encoded), offset, "total bytes")


def check_core(name, actions, result):
    rows = result["steps"]
    initial = result["initial"]
    equal(INITIAL, result["disk"], "no implicit saves")
    equal(INITIAL, initial["state"]["document"], "initial bytes")
    equal("Insert", rows[0]["state"]["mode"], "insert mode")
    if "send" in actions[1]:
        text = actions[1]["send"]
        sent = [r for r in rows if r["sequence"] is not None]
        check_sender(text, sent)
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        effects = sent[-1]["state"]["effects"]
        equal([{"assembled": text}, {"normalized": normalized}], effects[:2], "dispatch order")
        equal(normalized + INITIAL, sent[-1]["state"]["document"], "paste bytes")
    else:
        equal(len(actions), len(rows), "core event count")

    previous = initial
    for i, row in enumerate(rows):
        state = row["state"]
        event = row["event"]
        equal(None, row["clipboard"], "no clipboard side effect")
        if name == "P06-overflow" and i == 2:
            equal(
                {"error": f"detach paste exceeds {LIMIT} bytes before completion"},
                row["outcome"],
                "overflow",
            )
            equal(0, state["pending_bytes"], "clear on overflow")
            equal(INITIAL, state["document"], "overflow document")
            equal([], state["effects"], "overflow effects")
            continue
        render = row["outcome"]["render"]
        if event["kind"] == "paste_chunk" and not event["final_chunk"]:
            equal([], render["lines"], "pending rows")
            equal(previous["render"]["revision"], render["revision"], "pending render revision")
            for field in ("document", "dirty", "revision", "history", "grapheme_cursor"):
                equal(previous["state"][field], state[field], f"pending {field}")
            equal([], state["effects"], "pending effects")
        previous = {"render": render, "state": state}
    equal(0, rows[-1]["state"]["pending_bytes"], "pending at end")

    if name == "P04-final":
        equal("first second last end\n", state["document"], "one completed paste")
        equal(rows[0]["outcome"]["render"]["revision"] + 1, render["revision"], "single render")
    if name.startswith("P05-"):
        prefix = {"appearance": "old ", "mouse": "", "key": "z", "paste": "other "}[name[4:]]
        equal(prefix + "fresh end\n", state["document"], "interruption")
    if name.startswith("P06-"):
        equal(LIMIT, rows[1]["state"]["pending_bytes"], "exact limit")
        prefix = "z" if name == "P06-cancel" else ""
        equal(prefix + "fresh end\n", state["document"], "recovery")
    if name == "P08-undo-redo":
        pasted = MULTILINE.replace("\r\n", "\n") + INITIAL
        equal([6, 1], rows[1]["state"]["grapheme_cursor"], "multiline cursor")
        for i, expected in [(2, pasted), (3, INITIAL), (4, pasted)]:
            step = rows[i]["state"]
            equal(expected, step["document"], "history replay")
            equal(i != 3, step["dirty"], "dirty state")
            equal(1, len(step["history"]), "single history node")
            equal(i != 3, step["history"][0]["current"], "current history node")
        equal(
            initial["state"]["grapheme_cursor"], rows[3]["state"]["grapheme_cursor"], "undo cursor"
        )
        for i in (1, 3, 4):
            step = rows[i]["state"]
            rev = step["revision"]
            equal(
                [{"didChange": rev}, {"buffer:changed": rev}],
                step["effects"][-2:],
                "notification order",
            )
