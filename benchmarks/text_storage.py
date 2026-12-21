"""Measure the imported K1 coordinate tables alone, outside the timing pass."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "phase2"))
from cases import workload
from build import WORK, sha

MEASURE = """fn main() {
  let input = std/fd/read-all(core/platform/io/STDIN).!
  let frame = arena/init(8 * arena/mb)
  defer frame.release()
  let before = frame.used-bytes()
  let index = coordinates/new-in(frame, input)
  println(index.scalar-count())
  println(frame.used-bytes() - before)
}"""


def main():
    with tempfile.TemporaryDirectory(dir=WORK) as d:
        folder = Path(d) / "storage"
        folder.mkdir()
        source = ROOT / "candidate/text/coordinates.k1"
        shutil.copy2(source, folder)
        (folder / "build.k1").write_text("")
        (folder / "main.k1").write_text(MEASURE)
        subprocess.run(["k1", "build", ".", "--no-cache", "--optimize"], cwd=folder, check=True)
        results = {"source_sha256": sha(source.read_bytes())}
        for name, text in [
            ("benchmark", workload()[2]),
            ("max_ascii", "x" * 65536),
            ("demo", "a👋é\t漢 fox"),
        ]:
            data = text.encode()
            output = subprocess.check_output([folder / ".k1-out/storage"], input=data, cwd=folder)
            scalars, used = map(int, output.splitlines())
            if scalars != len(text):
                raise ValueError("wrong length")
            results[name] = {"input_bytes": len(data), "scalars": scalars, "index_bytes": used}
        (WORK / "storage.json").write_text(json.dumps(results, indent=2) + "\n")
        print(results)


if __name__ == "__main__":
    main()
