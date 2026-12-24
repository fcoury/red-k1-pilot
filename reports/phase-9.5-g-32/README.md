# Phase 9.5G.32 · Export, exit and restart

**Proceed with this workflow. Keep compatibility open.** [The demo](../../README.md#save-an-exported-search-result) uses two real editor processes and the unchanged Project Search and Session Restore scripts. With save and restore permission, the original result reappears without focus or navigation. Without panel permission, the file still opens.

## What crosses the restart

- **Export.** [The panel](../../src/plugins/project-panel.k1) retains the host's location and existing file stamp for one eligible match at Ctrl-Q. It has no dependency on later picker edits. Exporting again replaces the result.
- **Exit.** After the ordinary session callback succeeds, [session save](../../src/plugins/session-save.k1) checks the current owners and file, then commits the ordinary clean v2 snapshot and a host-only sibling together. The snapshot still has `{"panels":[],"focused":null}`. The session owner’s scoped `exported_panel:<cwd>` contains only command, leaf name, zero-based line and UTF-8 byte column, stamp and session timestamp.
- **Restart.** [The restore path](../../src/plugins/project-panel-restore.k1) requires the separate panel restore opt-in. [The host](../../src/plugins/project-panel-save.k1) checks the scoped snapshot, active file, current bytes, stamp and permissions before releasing text and again before display. The row is read-only. No new guest protocol, writer or native API was added.

## Evidence

All 807 inputs matched candidate `8d98c5e2bbc09185640e790252d2eb88958519c1` before [scoring](verified.json). The [contract](../../phase95g32/contract.md) and [commands](../../migration/README.md#phase-95g32-checks) cover reproduction. No G.32 cases were skipped.

- **Restart.** Both Rust profiles matched twice. The protected 30-case suite also passed twice in both profiles. The comparator rejected eight altered observations and a guest omitting persistence. All 72 comparisons passed across debug, release, sanitizer and ASan builds. Each build also passed [15 focused controls](controls.json). The installed release repeated the ten public journeys and 15 controls. Both terminal demos kept focus in the editor.
- **Privacy and downgrade.** After a real export the controls checked the state file and decoded JSON. Both were free of query and result text. With session only, search without panel access, or panel access without restore permission, G.32 and the archived G.31 release reopened the document. The worker trace contained no row delivery. A separate session-only save removed the companion. Regranting restore did not bring it back.
- **Query changes.** Both Rust profiles saved the last picker result, `cyan37`, despite the displayed export still showing `amber`. K1 intentionally restored `amber` at 2:7. A second explicit export correctly replaced it with `cyan37` at 3:8.
- **Independent review.** Both reviewers confirmed the permission and query behavior. They identified an observation defect in the G.24 reader. A wide or combining character moves the panel's string index without moving its display column. The [revised adapter](../../phase95g32/roundtrip.py) uses G.31's physical-root rule and requires the exact row count. The first eight cases were identical. Both added cases verified 2:5. Only version 2 used the fresh reserved cohort. Production stayed at `a74f95d`.
- **Earlier checks.** [182 earlier scripts](earlier.json) and the [CLI and terminal checks](health.json) passed. The first run passed 179, failed two, and deferred one. The first G.15 review compared a Rust debug resize before the lower breadcrumb appeared with a release frame after it appeared (`move-19-0`). A focused retry saw the breadcrumb settle by 90 ms. Timing is a plausible cause. The unchanged review and its deferred regression then passed 46 and 37 cases respectively on both Rust profiles and all four K1 builds.
- **G.7 picker capture.** The original check sampled the title without the trailing-line row, then missed the disconnect row on two retries. The failures did not identify the profile. In 36 diagnostic observations across six programs, five frames had the title first and the expected row within 7 ms. All 36 landed correctly. The unchanged full suite passed on the fourth run, including 55 additional terminal comparisons per K1 build.
- **Other checks.** The inherited G.5 wrapped-center difference remains 12 Rust guides versus 22 K1 guides. The four split and theme checks passed on the installed editor. The G.30 [plugin inventory](../phase-9.5-g-30/inventory.json) replayed identically. Ten of 13 bundled workflows have working examples. Agent, Git and Neotree remain incomplete.
- **Builds and timing.** Debug, optimized and sanitizer builds passed 111 static and 490 runtime tests each. ASan instrumented 1,317 functions. Both worker profiles passed 74 unit tests. macOS reported zero leaked bytes on save, authorized restart and session-only restart. The [ordinary cursor p95](motion.json) was 0.645 ms against the 16 ms ceiling at 60 Hz, excluding 20 warmups. The picker p95 was 0.192 ms. CPU idle ranged from 40% to 63% during the measurements.

| Code since G.31 | Added | Removed |
| --- | ---: | ---: |
| Production | 206 | 27 |
| K1 tests | 71 | 3 |
| Python checks and demo | 400 | 0 |
| **Tests and tools** | **471** | **3** |

Counts exclude docs and generated evidence. The [run log](../../migration/phase95/runs/38.md) records hashes. The existing storage, restore and panel operations remain partial. No new contract row is claimed.

## Limits and rollback

Keep one window and one ordinary active-file result. Changed files, replaced identities and ineligible panels do not restore a row. A corrupt number outside the supported integer range can still prevent a session write. G.31 and G.32 both preserve the prior state file on that failure.

Omit the panel grants to restore only the document. An ordinary session save without panel saving clears the current companion. For rollback, use the G.31 editor and worker together from `phase-9.5-g-31`. No snapshot conversion is needed for G.32-produced sessions. The older hand-seeded G.31 format retains its previous restrictions.
