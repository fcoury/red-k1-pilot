"""Local, single-client test protocol. Only launch coordinator-pinned binaries."""

import os
import signal
import struct
import subprocess
import time
from contextlib import contextmanager
from typing import NamedTuple


class Reply(NamedTuple):
    tag: str
    pending: int
    reserved: int
    body: bytes
    roundtrip_ns: int


@contextmanager
def deadline(seconds=15):
    def timeout(*_):
        raise TimeoutError("paste peer timed out")

    prior = signal.signal(signal.SIGALRM, timeout)
    try:
        signal.alarm(seconds)
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, prior)


class Peer:
    def __init__(self, binary, *args):
        self.proc = subprocess.Popen([binary, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def __enter__(self):
        return self

    def call(self, op, data=b""):
        header = struct.pack("<cI", op.encode(), len(data))
        with deadline():
            start = time.perf_counter_ns()
            self.proc.stdin.write(header)
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
            response = self.proc.stdout.read(13)
            if len(response) != 13:
                raise EOFError(f"short header for {op}")
            tag, pending, reserved, length = struct.unpack("<cIII", response)
            if length > 32 * 1024 * 1024:
                raise ValueError("unbounded peer response")
            body = self.proc.stdout.read(length)
            wall = time.perf_counter_ns() - start
        if len(body) != length:
            raise EOFError(f"short payload for {op}")
        return Reply(tag.decode(), pending, reserved, body, wall)

    def __exit__(self, exc, *_):
        try:
            if exc is None:
                with deadline():
                    self.proc.stdin.close()
                    if self.proc.stdout.read(1):
                        raise ValueError("trailing reply")
                    _, status, stats = os.wait4(self.proc.pid, 0)
                    self.proc.returncode = os.waitstatus_to_exitcode(status)
                    self.rss = stats.ru_maxrss  # bytes on macOS
                    if self.proc.returncode:
                        raise RuntimeError(f"peer exited {self.proc.returncode}")
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait()
            self.proc.stdout.close()
            self.proc.stdin.close()
