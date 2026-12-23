"""Run document and workspace searches on one generation with both explicit grants."""

from pathlib import Path
import json
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phase95g9"))
from reference_w import (
    WORK,
    COMMAND,
    command,
    install,
    ready,
    respond,
    keys,
    wait,
    showing,
    stable,
    launch,
    end,
    fixed,
)
from cases_w import case, symbol
from cases_y import symbol as local_symbol
from verify_w import host, require, verify


def check(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        c = case("both")
        cfg, server, flags = install(root, c, vm)
        flags += ["--grant-symbols", "lsp_symbols/LspDocumentSymbols"]
        # Extend just the temporary copy to serve the two request types
        # over the same stdio connection and check the current URI.
        body = server.read_text().replace(
            '"textDocumentSync": 1,', '"textDocumentSync": 1,"documentSymbolProvider":True,'
        )
        body = body.replace(
            'elif method == "workspace/symbol":',
            'elif method in ("workspace/symbol","textDocument/documentSymbol"):',
        )
        body = body.replace(
            'and isinstance(message["params"]["query"], str)',
            'and (method=="workspace/symbol" or message["params"]["textDocument"]["uri"]==uri)',
        )
        server.write_text(body)
        with launch(exe, root, [*flags, *c["files"]], settings=cfg) as run:
            ready(root, run, vm)
            for i in range(4):
                workspace = i % 2
                target = "other.rs" if i in (1, 2) else "sample.rs"
                if workspace:
                    result = [symbol("destination", 1 if i == 1 else 5, file=target)]
                    command(run, COMMAND)
                else:
                    result = [
                        local_symbol(f"local{n:03d}", 6 if i == 0 else 2, 3) for n in range(129)
                    ]
                    command(run, "LspDocumentSymbols")
                path = root / f"request-{i}"
                wait(run, lambda s: path.is_file())
                msg = json.loads(path.read_text())
                require(
                    msg["method"]
                    == ("workspace/symbol" if workspace else "textDocument/documentSymbol"),
                    "wrong server request",
                )
                respond(root, i, result=result)
                if workspace:
                    view = stable(run, c)
                    require(target in view["items"][0], "wrong workspace target")
                else:
                    wait(run, lambda s: any("129 symbols" in r and "Loading" not in r for r in s))
                keys(run, ["Enter"])
                pos = ["7:4", "2:4", "3:4", "6:4"][i]
                wait(
                    run,
                    lambda s: not showing(s)
                    and target in s[-2]
                    and s[-2].rstrip().endswith(" " + pos),
                )
            end(run)
        require(
            all((root / name).read_text() == body for name, body in c["files"].items()),
            "file changed",
        )


if __name__ == "__main__":
    fixed()
    info = json.loads((WORK / "verified.json").read_bytes())
    verify(info)
    for mode in host.MODES:
        check(host.program(mode), host.worker(mode))
        print(mode, "two document and two workspace jumps on one plugin passed")
    verify(info)
