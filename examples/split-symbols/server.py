"""Line-oriented symbol provider for the disposable example only."""

import json
import re
import sys


def outline(source):
    lines = source.splitlines()
    roots = []
    stack = []

    def pos(line, col):
        return dict(line=line, character=len(lines[line][:col].encode("utf-16-le")) // 2)

    for i, text in enumerate(lines):
        match = re.match(r"\s*(?:pub )?(mod|impl|fn)\s+(\w+).*{\s*$", text)
        if match:
            kind = {"mod": 2, "impl": 23, "fn": 6 if stack else 12}[match[1]]
            row = dict(
                name=match[2],
                kind=kind,
                children=[],
                range=dict(start=pos(i, match.start(1)), end=pos(i, len(text))),
                selectionRange=dict(start=pos(i, match.start(2)), end=pos(i, match.end(2))),
            )
            (stack[-1]["children"] if stack else roots).append(row)
            stack.append(row)
        elif text.strip() == "}" and stack:
            stack.pop()["range"]["end"] = pos(i, len(text))
    return roots if not stack else []


def reply(key, result):
    body = json.dumps(dict(jsonrpc="2.0", id=key, result=result)).encode()
    sys.stdout.buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
    sys.stdout.buffer.flush()


documents = {}
stream = sys.stdin.buffer
while header := stream.readline():
    size = int(header.split(b":", 1)[1])
    while stream.readline() not in (b"\r\n", b""):
        pass
    msg = json.loads(stream.read(size))
    method = msg.get("method")
    args = msg.get("params") or {}
    if method == "initialize":
        reply(msg["id"], dict(capabilities=dict(documentSymbolProvider=True, textDocumentSync=1)))
    elif method == "textDocument/didOpen":
        documents[args["textDocument"]["uri"]] = args["textDocument"]["text"]
    elif method == "textDocument/didChange":
        documents[args["textDocument"]["uri"]] = args["contentChanges"][-1]["text"]
    elif method == "textDocument/didClose":
        documents.pop(args["textDocument"]["uri"], None)
    elif method == "textDocument/documentSymbol":
        source = documents[args["textDocument"]["uri"]]
        reply(msg["id"], outline(source))
    elif method == "shutdown":
        reply(msg["id"], None)
    elif method == "exit":
        break
