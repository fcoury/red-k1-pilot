# G.5 review of cf2860d

Both readers tested immutable copies of the debug and optimized binaries in separate scratch directories. Each tried to refute the other's findings using independent terminal runs. The coordinator reproduced the results before integration. The 18 public cases had passed the draft. The following cases supplement them without changing the comparison contract.

| Confirmed observation | Source and repair | Reproducer |
| --- | --- | --- |
| In a 30-line indented document, `16G` reaches 16:1 in both editors. Red shows lines 5–26 and the draft shows 1–22. | Red's editor.rs GoToLine centers a numbered destination. Centralize `G`, `gg` and their counts in src/editor/vim.k1. | regressions_v.py mid, long, absolute, end |
| At the end of 20 three-segment lines, `G` leaves 19 empty rows in the draft. Red fills the view from a continuation of line 13. | src/wrap.k1 counts preceding runs from the last logical line. | wrapped-end, wrapped-tail, wrapped-absolute |
| From 1:1, `:e!` or `:w c.txt` drops seven guides to zero. Red retains all seven. A later motion restores them. | src/cli/workspace.k1 and src/plugins/events.k1 refresh a granted owner after invalidation even if no coordinates moved. | reload in regressions_v.py, refresh in live_v.py |
| With both original scripts loaded, press Down in `:ThemeBrowser`. During the modal dialog Red draws light guides. The draft shows blanks until dismissal. | src/plugins/guides.k1 projects the two standard guide colors during preview. The command still owns the queue. Listeners receive the ordered theme callbacks after dismissal. | theme in live_v.py checks the open dialog, cancellation and acceptance |

No independent findings were refuted. Ordinary wrapped movement, tabs, horizontal scrolling and failed plugin replacement were useful negative controls. The coordinator separately tested delayed frames, bad updates, retirement and the grant boundary with live_v.py and probe_v.py.

## Differences retained for review

- On 30 lines of four spaces and 160 x characters with wrapping, `16G` now shows lines 9–16 in both editors. Rust paints 12 normal guides on lines 9–12. K1 computes the active scope for the displayed rows and paints 22. The difference survives `l` and disappears on `j`. The extra diagnostic `wrapped_center` checks both observations and stores both raw sequences. It counts as a known difference outside the matching journeys.
- Rust preserves the cursor across `:e!` after moving. The pilot already reset it to 1:1. Keep that separate from same-position guide loss.
- See events_v.py for the explicit projections of duplicate notifications, resize metadata and the session-only theme selection. The comparison checks names and ordering. It does not claim identical callback timing or persistence.
- The viewport permission exposes logical text, including clipped portions of visible lines. A trusted script could retain that text in its own Lua state. The tests check the fields delivered per turn and do not imply an information-flow sandbox.

Run the [public suite](../migration/README.md#phase-95g5-checks) against an intact pinned checkout. No private input is required to reproduce these differences.
