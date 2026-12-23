"""Local stdio demo. Recognize simple Rust structs, fields and functions in memory."""

import json
import re
import sys


def outline(text):
    items = []
    fields = None
    for line, body in enumerate(text.splitlines()):
        if body.startswith("}"):
            fields = None
        m = re.match(r"^(struct |fn | +)(\w+)(.*)$", body)
        if not m:
            continue
        prefix, name, tail = m.groups()
        field = prefix.isspace() and fields is not None and tail.startswith(":")
        if not field and prefix.isspace():
            continue
        column = len(prefix)
        stop = column + len(name.encode("utf-16-le")) // 2
        pos = dict(start=dict(line=line, character=column), end=dict(line=line, character=stop))
        kind = 8 if field else 23 if prefix == "struct " else 12
        item = dict(kind=kind, name=name, range=pos, selectionRange=pos)
        if field:
            item["detail"] = tail[1:].strip().rstrip(",")
            fields.append(item)
        else:
            items.append(item)
            if kind == 23:
                fields = item["children"] = []
            else:
                item["detail"] = tail.split("{")[0].strip()
    return items


def reply(key, result):
    data = json.dumps(dict(jsonrpc="2.0", id=key, result=result)).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
    sys.stdout.buffer.flush()


stream = sys.stdin.buffer
docs = {}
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
        reply(msg["id"], dict(capabilities=dict(textDocumentSync=1, documentSymbolProvider=True)))
    elif method == "textDocument/didOpen":
        docs[uri] = doc["text"]
    elif method == "textDocument/didChange":
        docs[uri] = params["contentChanges"][-1]["text"]
    elif method == "textDocument/didClose":
        docs.pop(uri, None)
    elif method == "textDocument/documentSymbol":
        reply(msg["id"], outline(docs.get(uri, "")))
    elif method == "shutdown":
        reply(msg["id"], None)
    elif method == "exit":
        break
