"""Replay G.5 and G.6 with file-backed stdin on hosts where pipe writes stall.

Keep the original frames, worker, timeouts, decoding, checks and output files.
Only the private subprocess call in the older wire driver gets an input file.
"""

from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / name) for name in ("phase95g6", "phase95g5", "phase95g3", "phase95")]
import wire


class Transcript:
    @staticmethod
    def run(args, *, input, **kwargs):
        with tempfile.TemporaryFile(dir=kwargs["cwd"]) as stream:
            stream.write(input)
            stream.seek(0)
            return subprocess.run(args, stdin=stream, **kwargs)


if __name__ == "__main__":
    original = wire.subprocess
    try:
        wire.subprocess = Transcript
        for script in ("phase95g5/channel_v.py", "phase95g6/channel_p.py"):
            runpy.run_path(str(ROOT / script), run_name="__main__")
    finally:
        wire.subprocess = original
