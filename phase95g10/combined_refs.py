"""Exercise all three symbol commands on the same plugin and server."""

from pathlib import Path
import json
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_refs import host, verify, fixed, require
from reference_refs import WORK, COMMAND, launch, install, ready, respond, keys, wait, command, end
from cases_refs import location, case
from cases_w import symbol
from cases_y import symbol as local_symbol


def check(exe, vm):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        c = case("combined", [])
        cfg, server, flags = install(root, c, vm)
        flags += [
            "--grant-symbols",
            "lsp_symbols/LspDocumentSymbols",
            "--grant-workspace-symbols",
            "lsp_symbols/LspWorkspaceSymbols",
        ]
        # Only the disposable peer gets the extra capabilities.
        body = server.read_text().replace(
            '"textDocumentSync": 1,',
            '"textDocumentSync":1,"documentSymbolProvider":True,"workspaceSymbolProvider":True,',
        )
        body = body.replace(
            'elif method == "textDocument/references":',
            'elif method in ("textDocument/references","textDocument/documentSymbol","workspace/symbol"):',
        )
        body = body.replace(
            'and "position" in message["params"]',
            'and (method=="workspace/symbol" or message["params"]["textDocument"]["uri"]==uri)',
        )
        server.write_text(body)
        doc = "textDocument/documentSymbol"
        search = "workspace/symbol"
        refs = "textDocument/references"
        primary = "sample.rs"
        second = "other.rs"
        with launch(exe, root, [*flags, *c["files"]], settings=cfg) as run:
            ready(root, run, vm)
            for i, (method, result, query, marker, file, pos) in enumerate(
                [
                    (
                        doc,
                        [local_symbol(f"local{n:03d}", 6, 3) for n in range(129)],
                        "",
                        "129 symbols",
                        primary,
                        "7:4",
                    ),
                    (refs, [location(6), location(1, 3, second)], "", None, second, "2:4"),
                    (search, [symbol("foo", 5)], "", "1 symbols", primary, "6:4"),
                    (
                        refs,
                        [location(2, 3, second), location(7)],
                        "other",
                        "2 references",
                        second,
                        "3:4",
                    ),
                    (doc, [local_symbol("alpha", 1, 3)], "", "1 symbols", second, "2:4"),
                    (refs, [location(5)] * 65, "", "65 references", primary, "6:4"),
                ]
            ):
                command(
                    run,
                    {doc: "LspDocumentSymbols", search: "LspWorkspaceSymbols", refs: COMMAND}[
                        method
                    ],
                )
                path = root / f"request-{i}"
                wait(run, lambda s: path.is_file())
                msg = json.loads(path.read_bytes())
                require(msg["method"] == method, "wrong request")
                if method == refs:
                    require(
                        msg["params"]["position"] == dict(line={1: 6, 3: 5, 5: 1}[i], character=3),
                        "wrong cursor after jump",
                    )
                respond(root, i, result=result)
                if marker:
                    wait(
                        run, lambda s: any(marker in line and "Loading " not in line for line in s)
                    )
                    if query:
                        keys(run, [query])
                    keys(run, ["Enter"])
                wait(
                    run,
                    lambda s: file in s[-2]
                    and s[-2].rstrip().endswith(" " + pos)
                    and not any("┌" in x for x in s),
                )
            end(run)
        require(all((root / f).read_text() == v for f, v in c["files"].items()), "document changed")


if __name__ == "__main__":
    fixed()
    info = json.loads(
        (WORK / ("verified.json" if "--scored" in sys.argv else "public.json")).read_bytes()
    )
    verify(info)
    for mode in host.MODES:
        check(host.program(mode), host.worker(mode))
        print(mode, "all six jumps passed", flush=True)
    verify(info)
