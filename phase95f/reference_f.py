"""Freeze original tool dispatch, buffer state and saved bytes in isolated homes."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / "phase95")]
from baseline import STORE, guards, compare, receipts, digest, encode, environment
from build_f import PROFILES, WORK, observer
from cases_f import DOC, public, variants

BASE = HERE / "baseline.json"
TRACE = HERE / "visible.jsonl"


def protected():
    paths = [
        HERE / p
        for p in (
            "abi.md",
            "contract.md",
            "oracle.rs",
            "build_f.py",
            "cases_f.py",
            "reference_f.py",
        )
    ]
    paths += [
        ROOT / "phase95/baseline.py",
        ROOT / "reference/src/agent_tools.rs",
        ROOT / "reference/src/editor.rs",
        ROOT / "reference/src/editor/agent_payloads.rs",
        ROOT / "reference/tests/common/mock_lsp.rs",
    ]
    return dict(
        original=guards(),
        extra={str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths},
        observers={profile: digest(observer(profile).read_bytes()) for profile in PROFILES},
    )


def cause(reason):
    if "stale editor revision" in reason:
        return "stale"
    if "changed on disk" in reason:
        return "conflict"
    if "256 KiB" in reason:
        return "limit"
    if any(
        t in reason
        for t in [
            "editor edit",
            "editor position",
            "invalid apply_edits",
            "invalid write_file",
            "NUL bytes",
        ]
    ):
        return "invalid"
    raise ValueError(f"unclassified original error {reason[:84]}")


def project(name, replies, revision, dirty, text, disk):
    # Compare the whole page, and the relationship between the reported
    # write revision and the buffer observed independently after completion.
    results = []
    for item in replies:
        if item.get("error"):
            results.append(dict(error=item["error"]))
        elif "content" in item:
            results.append(
                {
                    k: item[k]
                    for k in (
                        "content",
                        "revision",
                        "exists",
                        "start_line",
                        "end_line",
                        "truncated",
                        "line_truncated",
                        "next_line",
                    )
                }
            )
        else:
            if item["revision"] != revision:
                raise ValueError("write receipt disagrees with live revision")
            results.append(
                {k: item[k] for k in ("ok", "applied", "saved", "changed", "created", "path")}
            )
    return dict(
        name=name, results=results, advanced=revision > 0, dirty=dirty, text=text, disk=disk
    )


def observe(mode, c):
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        root = Path(d)
        (root / ".red-agent-fixture").touch()
        path = root / DOC
        path.write_bytes(c["text"].encode())
        proc = subprocess.run(
            [observer(mode)],
            cwd=root,
            env=environment(root),
            capture_output=True,
            input=encode(c["calls"]),
            timeout=10,
        )
        if proc.returncode:
            raise ValueError(f"original {mode} failed {proc.returncode} {proc.stderr[:110]!r}")
        steps = json.loads(proc.stdout)
        if len(steps) != len(c["calls"]):
            raise ValueError("missing tool observation")
        results = []
        for call, step in zip(c["calls"], steps, strict=True):
            item = step["reply"]
            if item.get("error"):
                item = dict(error=cause(item["error"]))
            elif "path" in item:
                if item["path"] != str(path):
                    raise ValueError("unexpected write destination")
                item["path"] = DOC
            if call["tool"] == "read_file" and (
                step["text"] != c["text"] or step["dirty"] or step["disk"] != c["text"]
            ):
                raise ValueError("original read had side effects")
            results.append(item)
        final = steps[-1]
        if path.read_bytes() != final["disk"].encode():
            raise ValueError("disk observation disagrees")
        return project(
            c["name"], results, final["revision"], final["dirty"], final["text"], final["disk"]
        )


def faults(rows):
    for key, value in [
        ("advanced", True),
        ("dirty", True),
        ("disk", "wrong"),
        ("text", "wrong"),
        ("results", []),
    ]:
        yield [{**rows[0], key: value}, *rows[1:]]
    for name in ["overlap", "emoji", "write-stale", "external-change", "split-surrogate"]:
        yield [
            {**row, "results": [{"error": "wrong"}]} if row["name"] == name else row for row in rows
        ]
    yield list(reversed(rows))
    yield rows[:-1]
    yield rows[:1] + rows[:-1]


def challenge(rows):
    n = 0
    for altered in faults(rows):
        try:
            compare(rows, altered)
        except ValueError:
            n += 1
        else:
            raise ValueError("accepted faulty observation")
    return n


def hidden(data):
    return list(variants(int.from_bytes((STORE / data["cohort"] / "seed").read_bytes(), "little")))


def fixed():
    info = json.loads(BASE.read_bytes())
    if info["protected"] != protected() or info["trace"] != digest(TRACE.read_bytes()):
        raise ValueError("agent reference drift")
    return info


def freeze():
    if BASE.exists() or TRACE.exists():
        raise RuntimeError("refusing to overwrite original observations")
    STORE.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder = Path(tempfile.mkdtemp(dir=STORE, prefix="turns-"))
    (folder / "seed").write_bytes(secrets.token_bytes(32))
    data = dict(cohort=folder.name, protected=protected())
    for label, cases in [("public", list(public())), ("reserved", hidden(data))]:
        first = None
        for mode in PROFILES:
            for repeat in (1, 2):
                try:
                    with ThreadPoolExecutor(max_workers=3) as pool:
                        rows = list(pool.map(lambda c: observe(mode, c), cases))
                    if first is None:
                        first = rows
                    compare(first, rows)
                except Exception:
                    if label == "reserved":
                        raise RuntimeError("private original failed") from None
                    raise
                print(label, mode, repeat, len(rows), flush=True)
            if label == "public":
                index = next(i for i, c in enumerate(cases) if c["name"] == "emoji")
                fault = json.loads(encode(cases[index]))
                fault["calls"][1]["arguments"]["edits"][0]["end"]["character"] = 2
                invalid = observe(mode, fault)
                if (
                    invalid["results"][-1] != {"error": "invalid"}
                    or invalid["disk"] == first[index]["disk"]
                ):
                    raise ValueError("did not catch incorrect UTF-16 end")
        data[label] = receipts(cases, first)
        if label == "public":
            data["faults"] = challenge(first)
            trace = b"".join(encode(row) + b"\n" for row in first)
            data["trace"] = digest(trace)
    if data["protected"] != protected():
        raise RuntimeError("reference changed")
    TRACE.write_bytes(trace)
    BASE.write_text(json.dumps(data, indent=2) + "\n")
    fixed()


if __name__ == "__main__":
    freeze()
