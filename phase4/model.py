"""Independent text-and-tree model. No Red types, pointer ownership or binary adapter."""

from copy import deepcopy
from cases import LIMIT, MAX


class State:
    def __init__(self, text="", limit=32, revision=0):
        self.text = self.saved = text
        self.rev = revision
        self.cursor = (0, 0, 0)
        self.marks = [None] * 4
        self.tree = []
        self.current = -1
        self.selected = {}
        self.cap = max(1, limit)
        self.logical = self.saved_revision = 0
        self.next_revision = 1
        self.open = None

    def children(self, parent):
        return [i for i, node in enumerate(self.tree) if node["parent"] == parent]

    def choice(self, parent):
        count = len(self.children(parent))
        return self.selected.get(parent, count)

    def prune(self):
        if len(self.tree) <= self.cap:
            return
        keep = []
        pos = self.current
        while pos >= 0 and len(keep) < self.cap:
            keep.append(self.tree[pos])
            pos = keep[-1]["parent"]
        self.tree = keep[::-1]
        self.selected = {}
        for i, node in enumerate(self.tree):
            node["parent"] = i - 1
        self.current = len(self.tree) - 1

    def commit(self, cursor):
        if self.open is None:
            return 1
        self.cursor = cursor
        item, self.open = self.open, None
        if not item["edits"]:
            return 1
        item.update(parent=self.current, post=cursor, before=self.logical, after=self.next_revision)
        self.logical = self.next_revision
        self.next_revision += 1
        self.tree.append(item)
        self.selected[self.current] = len(self.children(self.current))
        self.current = len(self.tree) - 1
        self.prune()
        return 0

    def replace(self, a, b, body, applied):
        self.text = self.text[:a] + body + self.text[b:]
        self.rev = (self.rev + 1) % (1 << 64)
        applied.append((a, b, len(body)))
        for slot, mark in enumerate(self.marks):
            if mark is None:
                continue
            p, aff = mark
            if p < a:
                continue
            if p >= b and p != a:
                p += len(body) - (b - a)
            else:
                p = a + len(body) * aff
            self.marks[slot] = (p, aff)

    def apply(self, action, edits):
        op, a, b, c, d, text = action
        if op == 1:
            if self.open is not None:
                return 1
            self.cursor = (a, b, c)
            self.open = {"pre": self.cursor, "label": d, "edits": []}
        elif op == 2:
            if self.open is None:
                return 3
            if a > b or b > len(self.text):
                return 2
            if len((self.text[:a] + text + self.text[b:]).encode()) > LIMIT:
                return 5
            if self.text[a:b] == text:
                return 1
            if a and self.text[a - 1 : a + 1] == "\r\n":
                a -= 1
                text = "\r" + text
            if b and self.text[b - 1 : b + 1] == "\r\n":
                b += 1
                text += "\n"
            old = self.text[a:b]
            changes = self.open["edits"]
            if (
                not old
                and changes
                and not changes[-1][1]
                and changes[-1][0] + len(changes[-1][2]) == a
            ):
                changes[-1][2] += text
            else:
                changes.append([a, old, text])
            self.replace(a, b, text, edits)
        elif op == 3:
            return self.commit((a, b, c))
        elif op in (4, 5, 6, 7, 9) and self.open is not None:
            return 3
        elif op == 4:
            if self.current < 0:
                return 1
            item = self.tree[self.current]
            for start, old, new in reversed(item["edits"]):
                assert self.text[start : start + len(new)] == new
                self.replace(start, start + len(new), old, edits)
            self.current = item["parent"]
            self.logical = item["before"]
            self.cursor = item["pre"]
        elif op in (5, 6, 7):
            choices = self.children(self.current)
            if not choices:
                return 1
            index = self.choice(self.current)
            if op == 5:
                self.current = choices[index - 1]
                item = self.tree[self.current]
                for start, old, new in item["edits"]:
                    assert self.text[start : start + len(old)] == old
                    self.replace(start, start + len(old), new, edits)
                self.logical = item["after"]
                self.cursor = item["post"]
            else:
                self.selected[self.current] = min(
                    len(choices), max(1, index + (1 if op == 7 else -1))
                )
        elif op == 8:
            self.saved = self.text
            self.saved_revision = self.logical
        elif op == 9:
            self.cap = max(1, a)
            self.prune()
        elif op == 10:
            if b > len(self.text):
                return 2
            self.marks[a] = (b, c)
        elif op == 13:
            self.cursor = (a, b, c)
        elif op == 16:
            if self.open is None or self.open["edits"]:
                return 1
            self.open = None
        elif op != 14:
            raise ValueError(op)
        return 0

    def row(self, status, edits, full, checkpoint):
        nodes = []
        if full:
            for i, n in enumerate(self.tree):
                nodes.append(
                    (
                        n["parent"] + 1,
                        self.choice(i),
                        n["before"],
                        n["after"],
                        n["label"],
                        *n["pre"],
                        *n["post"],
                        len(n["edits"]),
                    )
                )
        values = (
            status,
            self.rev & MAX,
            self.rev >> 32,
            int(self.text != self.saved),
            int(self.logical != self.saved_revision),
            int(self.open is not None),
            *self.cursor,
            self.current + 1,
            len(self.tree),
            self.cap,
            self.choice(self.current),
            len(self.children(self.current)),
            len(self.open["edits"]) if self.open else 0,
            *(MAX if m is None else m[0] for m in self.marks),
            self.logical,
            self.saved_revision,
            self.next_revision,
            int(checkpoint is not None),
        )
        return values, tuple(edits), tuple(nodes), self.text.encode() if full else b""


def model(steps, mode=0):
    state = State()
    checkpoint = None
    rows = []
    for action in steps:
        op, a, b, c, d, text = action
        status = 0
        edits = []
        if op == 0:
            state = State(text, a, b + (c << 32))
            checkpoint = None
        elif op == 11:
            checkpoint = deepcopy(state)
            checkpoint.commit(state.cursor)
        elif op == 12:
            if checkpoint is None:
                status = 4
            else:
                state = deepcopy(checkpoint)
        elif op == 15:
            if checkpoint is None:
                status = 4
            checkpoint = None
        else:
            status = state.apply(action, edits)
        rows.append(state.row(status, edits, mode == 0 or op == 14, checkpoint))
    return rows
