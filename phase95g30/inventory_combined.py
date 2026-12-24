"""Check the bundled workflows with the original project search picker enabled."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_combined import host, fixed, verify, require
from reference_x import record as capture, public as sessions
from reference_combined import WORK, record as combined, public as combined_cases
from reference_ignored import record as ignored, public as ignored_cases
from reference_visibility import record as filters, public as filter_cases
from reference_wheel import record as scroll, public as scrolling
from reference_click import record as mouse, public as gestures
from reference_activate import record as activate, public as activations
from reference_panel import record as export_results, public as panels
from reference_preview import record as preview, public as visibility
from reference_literal import record as toggle, public as modes
from reference_recall import record as recall, public as past
from reference_split import record as split_result, public as splits
from reference_open import record as navigate, public as destinations
from reference_find import record as project, public as queries
from reference_press import record as click_pane, public as presses
from reference_scopes import record as scopes_pair, public as scopes_cases
from reference_panes import record as pair, public as layouts
from reference_jump import record as press, public as clicks
from reference_chain import record as trail, public as scopes
from reference_bar import record as bar, public as paths
from reference_hints import record as hints, public as tests
from reference_refs import record as references, public as examples
from reference_w import record as search, public as searches
from reference_z import record as symbols, public as outlines
from reference_p import record as progress, public as tasks
from reference_v import record as guides, public as views
from reference_s import ROOT, PROFILES, record, public
import diagnostics
from inventory_g import ENTRIES, reference_probe, candidate


def check(scored):
    fixed()
    info = json.loads((WORK / ("verified.json" if scored else "public.json")).read_bytes())
    verify(info)
    prior = json.loads((ROOT / "reports/phase-9.5-g-1/inventory.json").read_bytes())["plugins"]
    existing = json.loads((ROOT / "reports/phase-9.5-g-29/inventory.json").read_bytes())
    require(prior.keys() == ENTRIES.keys() and len(prior) == 13, "bundle drift")
    diag = json.loads((WORK / "diagnostics.json").read_bytes())
    require(diag["sources"] == diagnostics.inputs(), "diagnostic drift")
    results = {}
    for name, old in prior.items():
        for mode in PROFILES:
            require(reference_probe(name, mode) == old["red"], name + " original result changed")
        expected = existing[name]["load"]
        if name == "project_search":
            expected = "unknown event workspace_search:first_match"
        if name == "barbecue":
            expected = "unknown event window_bar:action:barbecue"
        if name == "lsp_symbols":
            expected = diag["results"][name]
            require("userdata value (field 'value')" in expected, "unexpected symbol configuration")
        if name == "fidget":
            expected = "runtime error: request requires a command"
        if name in ("indent_guides", "inlay_hints"):
            # The diagnostic VM has no viewport permission. The actual
            # authorized run below separately checks the guide plugin.
            expected = diag["results"][name]
            require("nil value (local 'layout')" in expected, "unexpected ungranted snapshot")
        require(diag["results"][name] == expected, "unexpected registration: " + name)
        results[name] = dict(
            load={
                "barbecue": "registered with breadcrumb grant",
                "project_search": "registered with project search grant",
                "indent_guides": "registered with viewport grant",
                "inlay_hints": "registered with inlay grant",
                "fidget": "registered with progress grant",
                "lsp_symbols": "registered with document symbol grant",
            }.get(name, expected),
            tests=len(old["red"]["tests"]),
            terminal={},
        )
    control = next(public())
    for mode in host.MODES:
        exe = host.program(mode)
        worker = host.worker(mode)

        def run(name):
            if name == "project_search":
                observed = project(exe, next(c for c in queries() if c["name"] == "retype"), worker)
                require(
                    [f["status"] for f in observed["frames"]]
                    == ["Type to search", "1 matches", "0 matches", "1 matches"]
                    and observed["frames"][-1]["items"]
                    == [["ink.txt", "src/:3:12", "red cobalt star"]]
                    and not observed["after"]["dirty"],
                    "wrong project search",
                )
                jump = navigate(exe, next(c for c in destinations() if c["name"] == "two"), worker)
                require(
                    jump["after"]["file"] == "blue.txt"
                    and jump["after"]["position"] == "2:4"
                    and jump["history"] == ["orchid39"],
                    "wrong opening",
                )
                for axis in ("horizontal", "vertical"):
                    c = next(c for c in splits() if c["name"] == axis + "-new")
                    pair_view = split_result(exe, c, worker)
                    a, b, again = pair_view["frames"]
                    require(
                        a == again
                        and a["axis"] == axis
                        and a["position"] == "2:4"
                        and a["active"] == 2
                        and b["position"] == "1:3"
                        and pair_view["history"] == ["orchid39"],
                        "wrong split result",
                    )
                browse = recall(exe, next(c for c in past() if c["name"] == "draft"), worker)
                require(
                    [v["query"] for v in browse["views"]]
                    == ["amber", "orchid39", "opens", "orchid39", "amber"]
                    and browse["before"] == browse["after"],
                    "wrong history traversal",
                )
                mode_change = toggle(exe, next(c for c in modes() if c["name"] == "round"), worker)
                require(
                    [(v["literal"], v["status"]) for v in mode_change["views"]]
                    == [(False, "4 matches"), (True, "2 matches"), (False, "4 matches")],
                    "wrong mode",
                )
                change = preview(
                    exe, next(c for c in visibility() if c["name"] == "restore"), worker
                )
                require(
                    [v["preview"] for v in change["views"]]
                    == ["v01 foo.bar", "v02 foo.bar", None, "v02 foo.bar"],
                    "wrong preview",
                )
                exported = export_results(
                    exe, next(c for c in panels() if c["name"] == "two"), worker
                )
                require(
                    [v["selected"] for v in exported["views"]] == [1, 2, 3, 2]
                    and len(exported["views"][0]["rows"]) == 6
                    and exported["final"]["file"] == "ink.txt",
                    "wrong panel",
                )
                jumped = activate(
                    exe, next(c for c in activations() if c["name"] == "reuse"), worker
                )
                require(
                    [v["position"] for v in jumped["views"]] == ["1:1", "2:5", "3:5", "2:5"]
                    and jumped["final"]["file"] == "blue.txt"
                    and jumped["state"] == [[], [], None],
                    "wrong panel activation",
                )
                selected = mouse(exe, next(c for c in gestures() if c["name"] == "select"), worker)
                jumped = mouse(
                    exe, next(c for c in gestures() if c["name"] == "other-column"), worker
                )
                require(
                    selected["views"][-1]["selected"] == 3
                    and selected["final"]["file"] == "ink.txt"
                    and jumped["final"]["position"] == "3:5"
                    and jumped["final"]["file"] == "blue.txt"
                    and jumped["state"] == selected["state"] == [[], [], None],
                    "panel gesture mismatch",
                )
                wheeled = scroll(
                    exe, next(c for c in scrolling() if c["name"] == "keyboard"), worker
                )
                require(
                    wheeled["views"][1]["selected"] == 4
                    and ":4:5:" in wheeled["views"][1]["rows"][0]
                    and wheeled["final"]["file"] == "blue.txt"
                    and wheeled["final"]["position"] == "7:5"
                    and wheeled["state"] == [[], [], None],
                    "wrong wheel destination",
                )
                changed = filters(
                    exe, next(c for c in filter_cases() if c["name"] == "reset"), worker
                )
                require(
                    [v["status"] for v in changed["views"]]
                    == ["0 matches", "4 matches", "0 matches"]
                    and changed["views"][1]["badges"] == ["+hidden"]
                    and not changed["stored"]["hidden"],
                    "wrong visibility change",
                )
                included = ignored(
                    exe, next(c for c in ignored_cases() if c["name"] == "both"), worker
                )
                require(
                    included["views"][3]["status"] == "2 matches"
                    and included["views"][3]["badges"] == ["literal", "+hidden", "+ignored"]
                    and included["views"][4]["status"] == "0 matches",
                    "wrong combined search",
                )
                joint = combined(
                    exe, next(c for c in combined_cases() if c["name"] == "ignored-only"), worker
                )
                require(
                    joint["views"][1]["status"] == "4 matches"
                    and joint["views"][1]["badges"] == ["+hidden", "+ignored"]
                    and joint["stored"]["hidden"]
                    and joint["stored"]["ignored"],
                    "combined visibility failed",
                )
                return "switched hidden and ignored files together with Ctrl-E, searched opted-in ignored and hidden matches, opened visible matches, reset filters, toggled preview and scrolled exported results"
            if name == "barbecue":
                result = bar(exe, next(c for c in paths() if c["name"] == "switch"), worker)
                labels = [f["trail"]["text"] for f in result["frames"]]
                require(
                    labels == ["lib   x.rs", "docs   readme.md", "lib   x.rs"],
                    "breadcrumb switch",
                )
                rendered = trail(exe, next(c for c in scopes() if c["name"] == "nested"), worker)
                require(
                    rendered["frames"][1]["trail"]["text"].endswith("󰆼 Box  󰊕 draw"),
                    "missing method",
                )
                picked = press(exe, next(clicks()), worker)
                require(picked["frames"][0]["position"] == "2:12", "parent click missed")
                panes = pair(exe, next(layouts()), worker)["frames"][1]["trails"]
                require(
                    len(panes) == 2
                    and panes[0]["text"].endswith("a.rs")
                    and panes[1]["text"].endswith("b.md"),
                    "missing second bar",
                )
                pair_result = scopes_pair(exe, next(scopes_cases()), worker)["frames"][-1]["trails"]
                require(
                    len(pair_result) == 2
                    and pair_result[0]["text"].endswith(" free")
                    and pair_result[1]["text"].endswith(" move"),
                    "missing independent outline",
                )
                for side, filename in enumerate(("paint.rs", "scale.rs")):
                    case = next(c for c in presses() if c["name"] == f"split-{side}")
                    result = click_pane(exe, case, worker)
                    jumped = result["frames"][0]
                    require(
                        result["initial"]["active"] == 2 - side
                        and jumped["active"] == 1 + side
                        and jumped["position"] == "2:12"
                        and jumped["file"] == filename,
                        f"inactive jump to {filename}",
                    )
                return "displayed two symbol trails and clicked the inactive pane's parent"
            if name == "inlay_hints":
                rendered = hints(exe, next(c for c in tests() if c["name"] == "parameter"), worker)
                line = rendered["lines"][1]
                require(
                    line["text"].endswith(" <- (value) => u32")
                    and line["ink"] == [([49, 49, 56], True, False)],
                    "wrong annotation",
                )
                return "displayed ordered parameter and type hints for a local language server"
            if name == "lsp_symbols":
                result = symbols(exe, next(c for c in outlines() if c["name"] == "third"), worker)
                require(
                    result["position"] == "129:4"
                    and result["frames"][-1]["preview"]
                    and len(result["frames"][-1]["items"]) == 1,
                    "symbol selection",
                )
                match = search(exe, next(c for c in searches() if c["name"] == "replace"), worker)
                require(
                    match["file"] == "other.rs"
                    and match["position"] == "5:4"
                    and match["queries"] == ["", "par"],
                    "workspace symbol navigation",
                )
                usage = references(exe, next(c for c in examples() if c["name"] == "next"), worker)
                require(
                    usage["file"] == "other.rs" and usage["position"] == "2:4", "reference jump"
                )
                return "filtered an incremental outline, searched workspace symbols and opened a reference"
            if name == "fidget":
                screens = progress(exe, next(tasks()), worker)["screens"]
                require(
                    "Parsing (60%) Indexing" in screens[1]["overlay"][0][1]
                    and screens[2]["overlay"][-1][1].endswith("rust ✔"),
                    "progress missing",
                )
                return "displayed progress and completion for a local server"
            if name == "indent_guides":
                screens = guides(exe, next(views()), worker)["screens"]
                require(
                    len(screens[0]["guides"]) == 7
                    and any(mark[3] for mark in screens[2]["guides"]),
                    "inactive guides",
                )
                return "drew guides and moved the active scope"
            if name == "session_restore":
                result = capture(exe, next(sessions()), worker)
                require(
                    [v["active"] for v in result["views"]] == ["b.txt"] * 3
                    and [b["path"] for b in result["snapshot"]["buffers"]] == ["b.txt"],
                    "unexpected dirty session entry",
                )
                return "saved clean subset and reopened through the unchanged script"
            if name == "cool_search":
                frames = record(exe, control, worker)["frames"]
                painted = [any("m" in ink or "M" in ink for _, ink in f["body"]) for f in frames]
                require(
                    painted == [True, True, False, True, True, False], "missing search lifecycle"
                )
                return "highlight, clear, repeat and clear"
            old = prior[name]
            outcome = candidate(name, old["red"]["primary"], exe, worker)
            require(outcome == existing[name]["terminal"][mode], "changed outcome: " + name)
            return outcome

        with ThreadPoolExecutor(max_workers=3) as pool:
            for name, answer in zip(prior, pool.map(run, prior), strict=True):
                results[name]["terminal"][mode] = answer
        print(mode, len(results), "plugin workflows checked", flush=True)
    verify(info)
    (WORK / "inventory.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    if "--diagnose" in sys.argv:
        diagnostics.WORK = WORK
        diagnostics.diagnose()
    else:
        check("--scored" in sys.argv)
