# Search review · Revision 2

The [original observations](visible.jsonl) remain unchanged. The [additional journeys](regressions_s.py) compare counted motions, editing a draft, clamping after a changed reload and consecutive keys sent in one terminal write. The [event sequence](events_s.py) includes repeated independent clears. Both reviews used the same Rust and K1 profiles. See [the findings](../migration/phase95/FINDINGS.md#batch-g2).

- A draft owns the prompt, and an older search owns the previous highlights. Keep a pending clear for the committed term while a draft is visible. Apply it on cancellation or empty submission. A new committed term invalidates it. A clear command can emit another clear event. A listener cannot recursively publish clears.
- When a search listener can interrupt Insert, K1 allows up to 30 ms from event enqueue for the response. The editor continues polling and leaves queued input with the decoder. This bounded wait protects rapid Escape without giving an unresponsive listener control of the editor.
- The matcher uses the versions in Red's lockfile. A pathological expression can rescan a long suffix once per match. Check elapsed time between groups of 32 matches, including empty matches. Return a third error sentinel (signed -3) after 250 ms. K1 discards the whole incomplete result. This soft limit cannot interrupt a single engine operation.
- On four deletion or reload journeys, tmux can retain one trailing uncolored erase cell after a line shrinks. The comparator disregards that cell only on those inputs, which have no trailing spaces. The burst cases save to a temporary file and compare the resulting bytes.

The matched scope still excludes operator searches, search history navigation, alternate search settings and Helix search. The search term is available only to a named Lua owner with the explicit grant. Actual provider traffic stays out of these tests.
