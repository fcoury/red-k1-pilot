"""Measure editor input with the existing engines, then also with a slow provider."""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work/phase95e"
sys.path.insert(0, str(ROOT / "phase9"))
from motion import measure


def provider(root):
    tool = root / "delayed"
    tool.write_text(f"#!{sys.executable} -ISB\n" + """from pathlib import Path
import time
print("job-ready",flush=True)
while not Path("release").exists():time.sleep(.02)
""")
    tool.chmod(0o700)
    (root / "delayed.lua").write_text("""local red=require("red")
red.command{name="Begin",run=function(ctx)
    local job,err=ctx.process.stream({command="wait"},function(host,e)
        if e.type=="stdout" then host.ui.message(e.line) end
        if e.type=="exit" and e.code==0 then host.ui.message("job-finished") end
    end)
    assert(job)
end}
""")
    return tool


if __name__ == "__main__":
    info = json.loads((WORK / "verified.json").read_bytes())
    for name, setup in [("motion", None), ("provider", provider)]:
        data = measure(
            info["host"], listen=True, package=ROOT / "examples/packages/visits", provider=setup
        )
        data["ordered_callbacks"] = 320
        data["slow_provider"] = bool(setup)
        (WORK / (name + ".json")).write_text(json.dumps(data, indent=2) + "\n")
        print(name, "median", data["median_ns"], "p95", data["p95_ns"], "ns", flush=True)
        if not data["passed"]:
            raise SystemExit("motion threshold failed")
