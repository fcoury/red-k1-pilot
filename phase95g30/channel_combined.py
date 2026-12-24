"""Prove that Ctrl-E needs two grants and one valid suspended action."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_combined import WORK, host, require, fixed
from reference_combined import PROFILES, filters
from channel_ignored import load, value, event, wanted, exchange, IGNORE, RESET, BINDING
from channel_visibility import VISIBILITY

ACTION = "toggle_all"


def change(seq, query, enabled, regex=True):
    return event(
        "filter", seq, action=ACTION, query=query, regex=regex, hidden=enabled, ignored=enabled
    )


def reply(seq, query, enabled, number, regex=True):
    return wanted(
        "ProjectToggle",
        seq,
        query=query,
        hidden=enabled,
        ignored=enabled,
        regex=regex,
        action=ACTION,
        request_id=number,
        preview=True,
        status="Searching (0/500)" if query else "Type to search",
    )


def check(vm):
    base = load()
    hidden = dict(base, project_hidden=True)
    ignored = dict(base, project_ignored=True)
    both = dict(hidden, project_ignored=True)
    cmd = dict(id=2, op="command", name="ProjectSearch")
    pre = [cmd, value(dict(value=None), 1), value(dict(value=None), 2)]
    start = [both, *pre]
    binding = dict(
        handle=1, visibility=VISIBILITY, ignore=IGNORE, hidden=False, ignored=False, reset=RESET
    )
    on = change(1, "abc", True)
    out = exchange(vm, [*start, on, change(2, "abc", False), change(3, "", True), value(None)])
    require(out[3]["params"]["project_search"] == binding, "changed initial payload")
    require(
        out[4:]
        == [
            reply(1, "abc", True, 1),
            reply(2, "abc", False, 2),
            reply(3, "", True, 0),
            dict(id=2, effects=[]),
        ],
        "unexpected toggle sequence",
    )
    for h in (False, True):
        for i in (False, True):
            for regex in (True, False):
                flags = filters(regex, h, i)
                load_both = dict(both, project_toggle=True)
                req = [
                    load_both,
                    *pre[:2],
                    value(dict(value=flags), 2),
                    change(1, "abc", not h, regex),
                    change(2, "abc", h, regex),
                    value(None),
                ]
                out = exchange(vm, req)
                require(
                    out[3]["params"]["project_search"]
                    == dict(binding, hidden=h, ignored=i, regex=regex, toggle=BINDING),
                    "wrong restoration",
                )
                require(
                    out[4:]
                    == [
                        reply(1, "abc", not h, 1, regex),
                        reply(2, "abc", h, 2, regex),
                        dict(id=2, effects=[]),
                    ],
                    "mixed state",
                )
    bad = []
    for owner in (
        base,
        hidden,
        ignored,
        dict(base, project_toggle=True),
        dict(base, config={"project_hidden": True, "project_ignored": True}),
        dict(ignored, config={"project_hidden": True}),
    ):
        bad.append([owner, *pre, on])
    # Even a forged shape matching the old hidden-only continuation must fail.
    old = change(1, "abc", True)
    del old["response"]["value"]["ignored"]
    bad.append([hidden, *pre, old])
    bad.append([*start, on, on])
    bad.append([*start, on, change(2, "abc", True)])
    bad.append([*start, on, event("timer", 1, timer_id="p-1-1")])
    for key, item in [
        ("hidden", False),
        ("hidden", 1),
        ("ignored", False),
        ("ignored", "true"),
        ("ignored", 1),
        ("regex", False),
        ("regex", 1),
        ("seq", 0),
        ("seq", 1.0),
        ("handle", 2),
        ("handle", 1.0),
        ("query", None),
        ("query", 1),
        ("request_id", 1),
        ("follow", True),
        ("extra", 0),
        ("action", "toggle_hidden"),
        ("action", "toggle_ignored"),
        ("action", "toggle_follow"),
        ("action", "reset_filters"),
        ("action", "toggle_regex"),
        ("action", "toggle_everything"),
        ("kind", "toggle"),
        ("kind", "toggle_all"),
    ]:
        wrong = change(1, "abc", True)
        wrong["response"]["value"][key] = item
        bad.append([*start, wrong])
    for key in ("hidden", "ignored", "regex", "seq", "query", "handle", "action"):
        wrong = change(1, "abc", True)
        del wrong["response"]["value"][key]
        bad.append([*start, wrong])
    declaration = '{ action = "toggle_all", key = "Ctrl-e", label = "Toggle hidden and ignored" },'
    for before, after in [
        (declaration, ""),
        (declaration, declaration + declaration),
        ('key = "Ctrl-e"', 'key = "C-e"'),
        ('key = "Ctrl-e"', 'key = "Ctrl-e / Alt-h"'),
        ('key = "Alt-f"', 'key = "CTRL-E"'),
        ('key = "Alt-f"', 'key = "Alt-f / C-e"'),
        ('key = "Alt-f"', 'key = "control-e"'),
        ('key = "Alt-f"', 'key = "\u00a0Ctrl-e"'),
        ('key = "Alt-f"', 'key = "a / C-E\u2003"'),
        ('key = "Alt-f"', 'key = "\u2009Ctrl-e\u3000"'),
        ('key = "Alt-f"', 'key = "\u00a0Alt-i"'),
        ('key = "Alt-f"', 'key = "Alt-h\u2003"'),
        ('key = "Alt-f"', 'key = "\u00a0F6"'),
        (declaration, '{ id = "toggle_all", key = "F9", label = "Alias" },' + declaration),
        (declaration, '{ id = "toggle_all", action = "other", key = "F9" },' + declaration),
        ('action = "toggle_all"', 'action = "toggle_follow"'),
        ('label = "Toggle hidden and ignored"', 'label = "Toggle everything"'),
        ('label = "Toggle hidden and ignored"', 'label = "Toggle hidden and ignored", extra=true'),
        ("action = M.picker_action,", ""),
    ]:
        assert before in base["source"]
        bad.append([dict(both, source=base["source"].replace(before, after)), *pre])
    for before, after in [
        ("red.state.hidden = enabled", "red.state.hidden = false"),
        ("red.state.ignored = enabled", "red.state.ignored = false"),
        ("red.state.ignored = enabled", "red.state.ignored = enabled; red.state.regex = false"),
        ("red.state.ignored = enabled", "red.state.ignored = enabled; red.state.follow = true"),
        ("red.state.ignored = enabled", 'red.ui.message("wrong"); red.state.ignored = enabled'),
        ("red.state.ignored = enabled", 'red.ui.message("wrong"); error("abort")'),
        ('red.storage.set("filters", {', 'red.storage.set("other", {'),
        (
            'red.storage.set("filters", {',
            'red.storage.set("filters", current); red.storage.set("filters", {',
        ),
        ('table.insert(badges, "+ignored")', 'table.insert(badges, "+hidden")'),
        ('table.insert(badges, "+hidden")', 'table.insert(badges, "+ignored")'),
        ("M.run_search(util.text(current.query))", "M.prepare_search(util.text(current.query))"),
        ("ignored = current.ignored,", "ignored = false,"),
        ("hidden = current.hidden,", "hidden = false,"),
        ("regex = current.regex,", "regex = false,"),
    ]:
        assert before in base["source"]
        bad.append([dict(both, source=base["source"].replace(before, after)), *pre, on])
    for name, options in [
        ("Alt-r", dict(project_toggle=True)),
        ("F4", dict(project_preview=True)),
        ("Alt-p", dict(project_preview=True)),
        ("Ctrl-q", dict(project_panel=True)),
        ("Ctrl-s", dict(project_open=True, project_root="/project", project_split=True)),
        ("C-v", dict(project_open=True, project_root="/project", project_split=True)),
    ]:
        guest = base["source"].replace('key = "Alt-f"', f'key = "Alt-f / \u2003{name}"')
        bad.append([dict(both, source=guest, **options), *pre])
    # An id on an unrelated shortcut must not prevent any grant combination
    # from opening. An alias on a protected action or key is still ambiguous.
    source = base["source"].replace(
        'action = "toggle_follow", key = "Alt-f"', 'id = "toggle_follow", key = "Alt-f"'
    )
    require(source != base["source"], "missing unrelated action")
    for owner in (dict(base, project_toggle=True), hidden, ignored, both):
        out = exchange(vm, [dict(owner, source=source), *pre, value(None)])
        require(
            out[3].get("method") == "OpenPicker" and out[-1] == dict(id=2, effects=[]),
            "rejected unrelated action alias",
        )
    for name, key in (
        ("toggle_hidden", "F9"),
        ("toggle_ignored", "F9"),
        ("toggle_follow", "Ctrl-e"),
        ("reset_filters", "F9"),
    ):
        entry = f'{{ id = "{name}", key = "{key}", label = "Alias" }},'
        bad.append(
            [dict(both, source=base["source"].replace(declaration, entry + declaration)), *pre]
        )
    for n, req in enumerate(bad):
        out = exchange(vm, req)
        error = dict(id=2, error="Plugin command failed")
        require(
            len(req) == len(out) and out[-1] in (error, dict(error, effects=[])),
            f"accepted invalid Ctrl-E exchange {n}: {out[-1]}",
        )
    return dict(invalid=len(bad), settings=8, empty=True, cancelled=True)


if __name__ == "__main__":
    fixed()
    data = {mode: check(host.worker(mode)) for mode in PROFILES}
    require(data["debug"] == data["release"], "worker mismatch")
    (WORK / "channel.json").write_text(json.dumps(data, indent=2) + "\n")
    print("Both profiles", data["release"])
