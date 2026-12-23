"""A local workspace/symbol fixture indexing only the two files created by preview.py."""

import json
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parent
docs = {(root / name).as_uri(): (root / name).read_text() for name in ("main.rs", "geometry.rs")}


def symbols(query):
    results = []
    for uri, text in docs.items():
        for line, body in enumerate(text.splitlines()):
            m = re.match(r"^(?:pub )?(fn|mod|struct) (\w+)", body)
            if not m:
                continue
            kind, name = m.groups()
            letters = iter(name.lower())
            if not all(c in letters for c in query.lower()):
                continue
            col = len(body[: m.start(2)].encode("utf-16-le")) // 2
            start = dict(line=line, character=col)
            end = dict(line=line, character=col + len(name.encode("utf-16-le")) // 2)
            loc = dict(uri=uri, range=dict(start=start, end=end))
            results.append(
                dict(name=name, kind={"fn": 12, "mod": 2, "struct": 23}[kind], location=loc)
            )
    return results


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
        reply(msg["id"], dict(capabilities=dict(textDocumentSync=1, workspaceSymbolProvider=True)))
    elif method == "textDocument/didOpen" and uri in docs:
        docs[uri] = doc["text"]
    elif method == "textDocument/didChange" and uri in docs:
        docs[uri] = params["contentChanges"][-1]["text"]
    elif method == "workspace/symbol":
        reply(msg["id"], symbols(params["query"]))
    elif method == "shutdown":
        reply(msg["id"], None)
    elif method == "exit":
        break
