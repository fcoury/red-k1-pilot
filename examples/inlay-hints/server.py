"""A local inlay hint fixture indexing only the file created by preview.py."""

import json
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parent
docs = {(root / name).as_uri(): (root / name).read_text() for name in ("sample.rs",)}


def hints(uri, region):
    # Recognize literals and the sample call. This is a deterministic
    # demo fixture and performs no inference on real projects.
    out = []
    for line, row in enumerate(docs.get(uri, "").splitlines()):
        if not region["start"]["line"] <= line < region["end"]["line"]:
            continue
        m = re.match(r"\s*let (\w+)\s*=\s*(.*);", row)
        if not m:
            continue

        def add(column, text, kind):
            char = len(row[:column].encode("utf-16-le")) // 2
            out.append(dict(position=dict(line=line, character=char), label=text, kind=kind))

        value = m[2]
        if value.isdigit():
            label = "i32"
        elif re.fullmatch(r"\d+\.\d+", value):
            label = "f64"
        elif value.startswith('"'):
            label = "&str"
        elif value == "area(width, height)":
            label = "i32"
            add(row.index("width", m.start(2)), "width:", 2)
            add(row.index("height", m.start(2)), "height:", 2)
        else:
            continue
        add(m.end(1), ": " + label, 1)
    return out


def reply(key, result):
    data = json.dumps(dict(jsonrpc="2.0", id=key, result=result)).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


stream = sys.stdin.buffer
while header := stream.readline():
    length = int(header.split(b":", 1)[1])
    while stream.readline() not in (b"\r\n", b""):
        pass
    msg = json.loads(stream.read(length))
    method = msg.get("method", "")
    params = msg.get("params") or {}
    doc = params.get("textDocument", {})
    uri = doc.get("uri")
    if method == "initialize":
        reply(msg["id"], dict(capabilities=dict(textDocumentSync=1, inlayHintProvider=True)))
    elif method == "textDocument/didOpen" and uri in docs:
        docs[uri] = doc["text"]
    elif method == "textDocument/didChange" and uri in docs:
        docs[uri] = params["contentChanges"][-1]["text"]
    elif method == "textDocument/inlayHint":
        reply(msg["id"], hints(uri, params["range"]))
    elif method == "shutdown":
        reply(msg["id"], None)
    elif method == "exit":
        break
