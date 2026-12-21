"""Recheck the session boundary against a repeating two-motion Rust control."""

from io import BytesIO
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "phase6"))
from build import oracle
from check import executable
from freeze import fixed
from harness import compare, invoke, normalized, pack, read_frame, replay, sha


def main():
    fixed()
    control = [("horizontal", 48, 10, 0, "abc\n", "lh")]
    rows = replay(oracle("release"), control)
    compare(replay(oracle("debug"), control), rows)
    frames = rows[0][1]
    if normalized(frames[0]) != normalized(frames[2]):
        raise ValueError("control did not return to its starting frame")
    stats = {}
    for mode in ("release", "asan"):
        binary = executable(mode)
        for count in (4096, 4097):
            data = pack([("stream", 48, 10, 0, "abc\n", ("lh" * 2049)[:count])])
            stream = BytesIO(invoke(binary, data, valid=count == 4096))
            for i in range(4097):
                if normalized(read_frame(stream)) != normalized(frames[i % 2]):
                    raise ValueError(f"frame {i}")
            if stream.read(1):
                raise ValueError("unexpected bytes after the maximum number of frames")
            stats[f"{mode}-{count}"] = {
                "matched_frames": 4097,
                "accepted": count == 4096,
                "sha256": sha(binary.read_bytes()),
            }
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
