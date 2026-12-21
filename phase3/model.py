"""Independent scalar-string specification for the pinned in-memory buffer contract."""

import bisect
import re
from cases import LIMIT, MAX

BREAK = re.compile(r"\r\n|[\r\n\v\f\x85\u2028\u2029]")


def position(current, starts, line, column):
    row = min(line, len(starts) - 1)
    if line >= len(starts):
        i = len(current)
    else:
        end = starts[row + 1] if row + 1 < len(starts) else len(current)
        body = current[starts[row] : end].removesuffix("\n").removesuffix("\r")
        i = starts[row] + min(len(body), column)
    return (
        i,
        len(current[:i].encode()),
        row,
        len(current[starts[row] : i].encode("utf-16-le")) // 2,
    )


def model(steps, mode=0):
    if not steps or steps[0][0] != 0:
        raise ValueError("an initial document is required")
    rows = []
    for op, a, b, c, d, replacement in steps:
        status = 0
        snapshot = b""
        query = (0, 0, 0, 0)
        if op == 0:
            current = "\n" if a == 2 and not replacement else replacement
            trusted = None if a == 1 else current
            rev = b + (c << 32)
            saves = 0
            slots = {}
            cache = None
        else:
            if op in (1, 2):
                start, end = (
                    (a, b)
                    if op == 1
                    else (position(current, starts, a, b)[0], position(current, starts, c, d)[0])
                )
                if start > end or end > len(current):
                    status = 2
                elif current[start:end] == replacement:
                    status = 1
                else:
                    changed = current[:start] + replacement + current[end:]
                    if len(changed.encode()) > LIMIT:
                        status = 4
                    else:
                        current = changed
                        rev = (rev + 1) & ((1 << 64) - 1)
                        cache = None
            elif op == 3:
                trusted = current
                saves += 1
            elif op == 4:
                slots[a] = (cache, (rev & MAX, rev >> 32, int(current != trusted), saves))
            elif op in (5, 6):
                if a not in slots:
                    status = 3
                elif op == 5:
                    snapshot, query = slots[a]
                else:
                    del slots[a]
            elif op == 7:
                query = position(current, starts, a, b)
            elif op == 8:
                if a > len(cache):
                    status = 5
                else:
                    prefix = cache[:a].decode(errors="ignore")
                    line = bisect.bisect_right(starts, len(prefix)) - 1
                    query = (line, len(prefix) - starts[line], len(prefix), len(prefix.encode()))
        if cache is None:
            cache = current.encode()
            starts = [0] + [m.end() for m in BREAK.finditer(current)]

        header = (
            status,
            rev & MAX,
            rev >> 32,
            int(current != trusted),
            saves,
            len(cache),
            len(current),
            len(starts),
            *query,
        )
        rows.append((header, cache if mode == 0 or op == 9 else b"", snapshot))
    return rows
