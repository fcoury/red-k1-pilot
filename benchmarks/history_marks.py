"""Supplementary history workload. Preserve the original unmarked timing score."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase4"))
from build import WORK, oracle, sha
from cases import replay_workload, edit, commit, mark
from check import snapshot, executable
from harness import compare, pack, replay
from measure import summary
from model import model


def main():
    verified = json.loads((WORK / "verified.json").read_bytes())
    if snapshot() != verified["sources"]:
        raise RuntimeError("history implementation changed")
    steps = replay_workload()
    at = next(i for i, action in enumerate(steps) if action[0] == 4)
    # The final replacement adds two scalars. Place marks inside the edit,
    # at the end, after the edit and at EOF. All four must move on every replay.
    steps[at - 2 : at] = [
        edit(30031, 30032, "🥝ab"),
        commit(30034),
        mark(0, 30033),
        mark(1, 30034, 0),
        mark(2, 30035),
        mark(3, 65538, 0),
    ]
    expected = model(steps, 1)
    report = {"input": sha(pack(steps, 1)), "steps": len(steps)}
    for language, path, original in [
        ("rust", oracle("release"), verified["oracles"]["release"]),
        ("k1", executable("release"), verified["builds"]["release"]["sha256"]),
    ]:
        if sha(path.read_bytes()) != original:
            raise RuntimeError(f"{language} executable changed")
        rows, stats = replay(path, steps, 1)
        compare(expected, rows)
        report[language] = {}
        for op, label in [(4, "undo"), (5, "redo")]:
            samples = []
            for i, (action, stat) in enumerate(zip(steps, stats, strict=True)):
                if action[0] != op:
                    continue
                before = rows[i - 1][0][15:19]
                after = rows[i][0][15:19]
                if max(before + after) == 0xFFFFFFFF or any(a == b for a, b in zip(before, after)):
                    raise ValueError("expected an edit shifting populated marks")
                samples.append(stat[0])
            report[language][label] = summary(samples)
            print(language, label, report[language][label]["p95_ns"], "ns")
    (WORK / "marks.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
