#!/usr/bin/env python3
"""Local stdio fixture. Reconstruct each document from UTF-16 LSP changes."""

import json
from pathlib import Path
import sys
import time

root = Path(__file__).parent
options = json.loads((root / "options.json").read_bytes())
docs = {}
versions = {}


def offset(text, pos):
    lines = text.split("\n")
    num, units = pos["line"], pos["character"]
    if not 0 <= num < len(lines) or units < 0:
        raise ValueError("bad coordinate")
    line = lines[num].removesuffix("\r").encode("utf-16-le")
    if units * 2 > len(line):
        raise ValueError("past EOL")
    return sum(len(x) + 1 for x in lines[:num]) + len(line[: units * 2].decode("utf-16-le"))


def send(value):
    body = json.dumps({"jsonrpc": "2.0", **value}, ensure_ascii=False).encode()
    wire = f"Content-Length: {len(body)}\r\n\r\n".encode() + body
    if options.get("fragment"):
        sys.stdout.buffer.write(wire[:10])
        sys.stdout.buffer.flush()
        time.sleep(0.02)
        wire = wire[10:]
    sys.stdout.buffer.write(wire)
    sys.stdout.buffer.flush()


def log(**entry):
    with (root / "events.jsonl").open("ab") as f:
        f.write(json.dumps(entry, ensure_ascii=False).encode() + b"\n")


def run():
    while True:
        headers = {}
        while True:
            line = sys.stdin.buffer.readline()
            if not line:
                return
            if line == b"\r\n":
                break
            name, value = line.decode().split(":", 1)
            headers[name.lower()] = value.strip()
        message = json.loads(sys.stdin.buffer.read(int(headers["content-length"])))
        method = message.get("method", "")
        params = message.get("params") or {}
        doc = params.get("textDocument", {})
        uri = doc.get("uri", "")
        report = {"method": method}
        if method == "initialize":
            send(
                dict(
                    id=message["id"],
                    result={
                        "capabilities": {
                            "textDocumentSync": options["sync"],
                            "documentFormattingProvider": True,
                        }
                    },
                )
            )
        elif method == "textDocument/didOpen":
            versions[uri] = doc["version"]
            docs[uri] = doc["text"]
            report.update(text=docs[uri], version=versions[uri], uri=uri)
        elif method == "textDocument/didChange":
            if doc["version"] <= versions[uri]:
                raise ValueError("non-increasing version")
            versions[uri] = doc["version"]
            changes = params["contentChanges"]
            for change in changes:
                if "range" in change:
                    r = change["range"]
                    lo, hi = offset(docs[uri], r["start"]), offset(docs[uri], r["end"])
                    if hi < lo:
                        raise ValueError("backwards edit")
                    docs[uri] = docs[uri][:lo] + change["text"] + docs[uri][hi:]
                else:
                    docs[uri] = change["text"]
            report.update(text=docs[uri], version=versions[uri], uri=uri, changes=changes)
        elif method == "textDocument/didSave":
            report.update(uri=uri, text=docs[uri])
        elif method == "textDocument/didClose":
            report.update(uri=uri)
            docs.pop(uri, None)
        elif method == "textDocument/formatting":
            log(method=method, uri=uri, id=message["id"])
            if options.get("delayed"):
                until = time.monotonic() + 5
                while not (root / "release").exists() and time.monotonic() < until:
                    time.sleep(0.01)
            send(dict(id=message["id"], result=options.get("edits", [])))
            log(method="reply", id=message["id"])
            continue
        elif method == "$/cancelRequest":
            report.update(id=params["id"])
        elif method == "exit":
            log(**report)
            return
        elif "id" in message:
            send(dict(id=message["id"], result=None))
        log(**report)
        if method == "textDocument/didOpen" and options.get("diagnose"):
            send(
                dict(
                    method="textDocument/publishDiagnostics",
                    params={
                        "uri": uri,
                        "version": versions[uri],
                        "diagnostics": [
                            {
                                "range": {
                                    "start": {"line": 0, "character": 0},
                                    "end": {"line": 0, "character": 1},
                                },
                                "severity": 1,
                                "message": "fixture diagnostic",
                            }
                        ],
                    },
                )
            )


if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        log(method="error", detail=str(e))
        raise
