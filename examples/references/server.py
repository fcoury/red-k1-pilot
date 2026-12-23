"""A local word lookup fixture indexing only the two files created by preview.py."""

import json
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parent
docs = {(root / name).as_uri(): (root / name).read_text() for name in ("main.rs", "geometry.rs")}


def references(uri, position):
    # A word index for this disposable example. Use LSP code units on the wire.
    def units(text):
        return len(text.encode("utf-16-le")) // 2

    lines = docs.get(uri, "").splitlines()
    line = position["line"]
    col = position["character"]
    if line >= len(lines):
        return []
    for word in re.finditer(r"\w+", lines[line]):
        if units(lines[line][: word.start()]) <= col < units(lines[line][: word.end()]):
            break
    else:
        return []
    results = []
    pattern = re.compile(r"\b" + re.escape(word[0]) + r"\b")
    for file, text in docs.items():
        for i, row in enumerate(text.splitlines()):
            for match in pattern.finditer(row.split("//", 1)[0]):
                start = dict(line=i, character=units(row[: match.start()]))
                end = dict(line=i, character=units(row[: match.end()]))
                results.append(dict(uri=file, range=dict(start=start, end=end)))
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
        reply(msg["id"], dict(capabilities=dict(textDocumentSync=1, referencesProvider=True)))
    elif method == "textDocument/didOpen" and uri in docs:
        docs[uri] = doc["text"]
    elif method == "textDocument/didChange" and uri in docs:
        docs[uri] = params["contentChanges"][-1]["text"]
    elif method == "textDocument/references":
        reply(msg["id"], references(uri, params["position"]))
    elif method == "shutdown":
        reply(msg["id"], None)
    elif method == "exit":
        break
