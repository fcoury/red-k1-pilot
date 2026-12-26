# Migration tooling

[The application source](../src/README.md) is separate from the pilot. Use [the native guide](../src/cli/README.md) to build and run the standalone editor. The in-memory comparison host remains available with `env -u NO_COLOR python3 -B phase6/show.py`.

## Phase 9.5G.36 checks

This verification-only batch uses the [G.35 binaries](../reports/phase-9.5-g-35/earlier.json). The [runner](../phase95g36/check_helpers.py) checks their content hashes and the pinned helper source before replaying the [public probes](../phase95g36/visible.jsonl). Run from the pilot root with the corresponding build receipts.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g36" python3 -B phase95g36/check_helpers.py
env -u NO_COLOR PYTHONPATH="$PWD/phase95c" python3 -B phase95c/regressions_c.py
env -u NO_COLOR python3 -B migration/phase95/inventory.py
```

The coordinator uses `--score` only after review and freeze, with the reserved seed held outside Git. A changed build needs its own verified receipts before reuse. See the [contract](../phase95g36/contract.md) and [report](../reports/phase-9.5-g-36/README.md).

## Phase 9.5G.35 checks

Use the [existing build and inventory sequence](#phase-95g30-checks). The [directory adapter](../phase95g35/tree.py) runs the unchanged script in both terminals, using a fresh workspace separate from its home.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g35" python3 -B phase95g35/verify.py
env -u NO_COLOR PYTHONPATH="$PWD/phase95g35" python3 -B phase95g35/controls.py
```

Only the coordinator uses `--score` on a reviewed, frozen candidate with a fresh cohort. See the [contract](../phase95g35/contract.md) and [incremental evidence](../reports/phase-9.5-g-35/README.md).

## Phase 9.5G.34 checks

**Fixture only.** The status runner requires a private configuration-free repository under `/private/tmp`. Ordinary repositories remain unsupported.

Use the [G.30 build and inventory sequence](#phase-95g30-checks). The [dashboard adapter](../phase95g34/dashboard.py) creates private repositories and supplies real status bytes to the original Red process fixture. It uses the [G.33 scoring setup](../phase95g33/verify.py) with the [G.31 runner](../phase95g31/check.py).

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g34" python3 -B phase95g34/verify.py
env -u NO_COLOR PYTHONPATH="$PWD/phase95g34" python3 -B phase95g34/controls.py
```

Only the coordinator uses `--score` on the frozen candidate with a fresh cohort. See the [contract](../phase95g34/contract.md) and [report](../reports/phase-9.5-g-34/README.md).

## Phase 9.5G.33 checks

Use the [existing build and inventory checks](#phase-95g30-checks). Run from the pilot root in disposable homes. The [history adapter](../phase95g33/history.py) runs the shipped command with real edits. The [G.31 runner](../phase95g31/check.py) handles profiles, commitments and scoring.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g33" python3 -B phase95g33/verify.py
env -u NO_COLOR PYTHONPATH="$PWD/phase95g33" python3 -B phase95g33/controls.py
```

Use `--score` only after review and freeze with a fresh cohort. The [G.33 agreement](../phase95g33/contract.md) distinguishes the original trace from version 2. See [results and rollback](../reports/phase-9.5-g-33/README.md).

## Phase 9.5G.32 checks

Use the [G.30 build and inventory commands](#phase-95g30-checks). Run from the pilot root with disposable projects. The [two-launch adapter](../phase95g32/roundtrip.py) uses the G.4 session, G.24 export and G.31 restore helpers. The [contract](../phase95g32/contract.md) describes the separate Rust query-change observation.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g32" python3 -B phase95g32/verify.py
env -u NO_COLOR PYTHONPATH="$PWD/phase95g32" python3 -B phase95g32/controls.py
```

The coordinator uses `verify.py --score` only on the reviewed candidate with the version 2 cohort. Add `--previous` to the controls to test an actual downgrade with the G.31 binaries saved under `.work/phase95g32/previous-editor` and `.work/phase95g32/previous-worker`. See [results and rollback](../reports/phase-9.5-g-32/README.md).

## Phase 9.5G.31 checks

Use the [G.30 build and inventory commands](#phase-95g30-checks) and run the [G.31 adapter](../phase95g31/restore_panel.py) from the pilot root. It reuses the G.3 session and G.24 terminal helpers. Keep the [baseline](../phase95g31/baseline.json) fixed.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g31" python3 -B phase95g31/check.py
env -u NO_COLOR PYTHONPATH="$PWD/phase95g31" python3 -B phase95g31/controls.py
```

Use `check.py --score` only for the reviewed frozen candidate with its own reserved cohort. See [verification and rollback](../reports/phase-9.5-g-31/README.md).

## Phase 9.5G.30 checks

Read the [contract](../phase95g30/contract.md), [protocol](../phase95g30/abi.md) and [review results](../reports/phase-9.5-g-30/README.md#review-and-repairs). Use the pinned Rust binaries and disposable homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g30/inventory_combined.py --diagnose
env -u NO_COLOR python3 -B phase95g30/verify_combined.py
env -u NO_COLOR python3 -B phase95g30/channel_combined.py
env -u NO_COLOR python3 -B phase95g30/live_combined.py
env -u NO_COLOR python3 -B phase95g30/inventory_combined.py
env -u NO_COLOR python3 -B phase95g30/review_combined.py
env -u NO_COLOR python3 -B phase95g30/regressions_combined.py
```

Use `verify_combined.py --score` only after freezing the candidate. Add `--scored` to the five checks that follow it. The [terminal](../reports/phase-9.5-g-30/terminal_combined.py) and [leak](../reports/phase-9.5-g-30/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-30/quiet_check.py) after all other terminal checks exit.

After the G.29 public run, use [the G.30 adapter](../phase95g30/previous_combined.py) for the earlier review suite. It checks the original Ctrl-E denial with either or both grants missing. The G.30 journeys cover its new behavior with both grants. Keep the earlier G.19 configuration and G.20 isolated split replays.

## Phase 9.5G.29 checks

Read the [contract](../phase95g29/contract.md), [protocol](../phase95g29/abi.md) and [review results](../reports/phase-9.5-g-29/README.md#review-and-repairs). Use the version 2 observations and the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase95g29/port_ignored.py
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g29/inventory_ignored.py --diagnose
env -u NO_COLOR python3 -B phase95g29/verify_ignored.py
env -u NO_COLOR python3 -B phase95g29/channel_ignored.py
env -u NO_COLOR python3 -B phase95g29/live_ignored.py
env -u NO_COLOR python3 -B phase95g29/inventory_ignored.py
env -u NO_COLOR python3 -B phase95g29/review_ignored.py
env -u NO_COLOR python3 -B phase95g29/regressions_ignored.py
```

Use `verify_ignored.py --score` only after freezing the candidate. Add `--scored` to the five checks that follow it. The [terminal](../reports/phase-9.5-g-29/terminal_ignored.py) and [leak](../reports/phase-9.5-g-29/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-29/quiet_check.py) after all other terminal checks exit.

Keep the [G.19 configuration replay](../reports/phase-9.5-g-28/prior_open.py) in the earlier suites. The [G.29 privacy control](../phase95g29/review_ignored.py) checks the original recall case separately from the version 2 comparison.

After the G.20 public run, use `env -u NO_COLOR python3 -B reports/phase-9.5-g-29/isolated_split.py` to check the repeated split and undo journey with its generated preference directory excluded.

## Phase 9.5G.28 checks

Read the [contract](../phase95g28/contract.md), [protocol](../phase95g28/abi.md) and [review results](../reports/phase-9.5-g-28/README.md#review-and-repairs). Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase95g28/port_visibility.py
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g28/inventory_visibility.py --diagnose
env -u NO_COLOR python3 -B phase95g28/verify_visibility.py
env -u NO_COLOR python3 -B phase95g28/channel_visibility.py
env -u NO_COLOR python3 -B phase95g28/live_visibility.py
env -u NO_COLOR python3 -B phase95g28/inventory_visibility.py
env -u NO_COLOR python3 -B phase95g28/review_visibility.py
env -u NO_COLOR python3 -B phase95g28/regressions_visibility.py
```

In cumulative checks, run [the G.19 review adapter](../reports/phase-9.5-g-28/prior_open.py) after `phase95g19/verify_open.py`. It applies the G.28 rule that configuration data stays out of search results. The optional `--previous` flag verifies G.27's historical result with the saved G.27 release pair.

Use `verify_visibility.py --score` only after freezing the candidate. Add `--scored` to the five checks that follow it. The [terminal](../reports/phase-9.5-g-28/terminal_visibility.py) and [leak](../reports/phase-9.5-g-28/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-28/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.27 checks

Read the [contract](../phase95g27/contract.md), [protocol](../phase95g27/abi.md) and [review results](../reports/phase-9.5-g-27/README.md#review-and-repairs). Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g27/inventory_wheel.py --diagnose
env -u NO_COLOR python3 -B phase95g27/verify_wheel.py
env -u NO_COLOR python3 -B phase95g27/channel_wheel.py
env -u NO_COLOR python3 -B phase95g27/live_wheel.py
env -u NO_COLOR python3 -B phase95g27/inventory_wheel.py
env -u NO_COLOR python3 -B phase95g27/review_wheel.py
env -u NO_COLOR python3 -B phase95g27/regressions_wheel.py
```

Use `verify_wheel.py --score` only after freezing the candidate. Add `--scored` to the five checks that follow it. The [terminal](../reports/phase-9.5-g-27/terminal_wheel.py) and [leak](../reports/phase-9.5-g-27/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-27/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.26 checks

Read the [contract](../phase95g26/contract.md), [protocol](../phase95g26/abi.md) and [review results](../reports/phase-9.5-g-26/README.md#review-and-repairs). Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g26/inventory_click.py --diagnose
env -u NO_COLOR python3 -B phase95g25/channel_activate.py
env -u NO_COLOR python3 -B phase95g26/verify_click.py
env -u NO_COLOR python3 -B phase95g26/channel_click.py
env -u NO_COLOR python3 -B phase95g26/live_click.py
env -u NO_COLOR python3 -B phase95g26/inventory_click.py
env -u NO_COLOR python3 -B phase95g26/review_click.py
env -u NO_COLOR python3 -B phase95g26/regressions_click.py
```

Use `verify_click.py --score` only after freezing the candidate. Add `--scored` to the five checks that follow it. The [terminal](../reports/phase-9.5-g-26/terminal_click.py) and [leak](../reports/phase-9.5-g-26/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-26/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.25 checks

Read the [contract](../phase95g25/contract.md), [protocol](../phase95g25/abi.md) and [review results](../reports/phase-9.5-g-25/README.md#review-and-repairs). Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g25/inventory_activate.py --diagnose
env -u NO_COLOR python3 -B phase95g24/channel_panel.py
env -u NO_COLOR python3 -B phase95g25/channel_activate.py
env -u NO_COLOR python3 -B phase95g25/verify_activate.py
env -u NO_COLOR python3 -B phase95g25/live_activate.py
env -u NO_COLOR python3 -B phase95g25/inventory_activate.py
env -u NO_COLOR python3 -B phase95g25/review_activate.py
env -u NO_COLOR python3 -B phase95g25/regressions_activate.py
```

Use `verify_activate.py --score` only after freezing the candidate. Add `--scored` to the four checks that follow it. The [terminal](../reports/phase-9.5-g-25/terminal_activate.py) and [leak](../reports/phase-9.5-g-25/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-25/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.24 checks

Read the [contract](../phase95g24/contract.md), [protocol](../phase95g24/abi.md) and [review results](../reports/phase-9.5-g-24/README.md#review-and-repairs). The [second cohort](../phase95g24/cohort_panel_v2.py) verifies the original baseline before loading fresh reserved projects. Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g24/inventory_panel.py --diagnose
env -u NO_COLOR python3 -B phase95g23/channel_preview.py
env -u NO_COLOR python3 -B phase95g24/channel_panel.py
env -u NO_COLOR python3 -B phase95g24/verify_panel.py
env -u NO_COLOR python3 -B phase95g24/live_panel.py
env -u NO_COLOR python3 -B phase95g24/inventory_panel.py
env -u NO_COLOR python3 -B phase95g24/review_panel.py
env -u NO_COLOR python3 -B phase95g24/regressions_panel.py
```

Use `verify_panel.py --score` only after freezing the candidate. Add `--scored` to the four checks that follow it. The [terminal](../reports/phase-9.5-g-24/terminal_panel.py) and [leak](../reports/phase-9.5-g-24/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-24/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.23 checks

Read the [contract](../phase95g23/contract.md), [protocol](../phase95g23/abi.md) and [review results](../reports/phase-9.5-g-23/README.md#review-and-repairs). The [second cohort](../phase95g23/cohort_v2.py) verifies the original baseline and supplies fresh reserved projects for the repaired candidate. Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g23/inventory_preview.py --diagnose
env -u NO_COLOR python3 -B phase95g20/channel_split.py
env -u NO_COLOR python3 -B phase95g23/channel_preview.py
env -u NO_COLOR python3 -B phase95g23/verify_preview.py
env -u NO_COLOR python3 -B phase95g23/live_preview.py
env -u NO_COLOR python3 -B phase95g23/inventory_preview.py
env -u NO_COLOR python3 -B phase95g23/review_preview.py
env -u NO_COLOR python3 -B phase95g23/regressions_preview.py
```

The G.20 channel check exercises the earlier protocol’s index-zero metadata. Running it alongside the preview check catches incompatible changes before a reserved score. Use `verify_preview.py --score` only after freezing the candidate. Add `--scored` to the four checks that follow it. The [terminal](../reports/phase-9.5-g-23/terminal_preview.py) and [leak](../reports/phase-9.5-g-23/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-23/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.22 checks

Read the [contract](../phase95g22/contract.md), [protocol](../phase95g22/abi.md) and [review results](../reports/phase-9.5-g-22/README.md#review-and-repairs). Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g22/inventory_literal.py --diagnose
env -u NO_COLOR python3 -B phase95g22/channel_literal.py
env -u NO_COLOR python3 -B phase95g22/verify_literal.py
env -u NO_COLOR python3 -B phase95g22/live_literal.py
env -u NO_COLOR python3 -B phase95g22/inventory_literal.py
env -u NO_COLOR python3 -B phase95g22/review_literal.py
env -u NO_COLOR python3 -B phase95g22/regressions_literal.py
```

Use `verify_literal.py --score` only after freezing the candidate. Add `--scored` to the four checks that follow it. The [terminal](../reports/phase-9.5-g-22/terminal_literal.py) and [leak](../reports/phase-9.5-g-22/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-22/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.21 checks

Read the [contract](../phase95g21/contract.md), [protocol](../phase95g21/abi.md) and [review results](../reports/phase-9.5-g-21/README.md#review-and-repairs). Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g21/inventory_recall.py --diagnose
env -u NO_COLOR python3 -B phase95g21/channel_recall.py
env -u NO_COLOR python3 -B phase95g21/verify_recall.py
env -u NO_COLOR python3 -B phase95g21/live_recall.py
env -u NO_COLOR python3 -B phase95g21/inventory_recall.py
env -u NO_COLOR python3 -B phase95g21/review_recall.py
env -u NO_COLOR python3 -B phase95g21/regressions_recall.py
```

Use `verify_recall.py --score` only after freezing the candidate. Add `--scored` to the four checks that follow it. The [terminal](../reports/phase-9.5-g-21/terminal_recall.py) and [leak](../reports/phase-9.5-g-21/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-21/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.20 checks

Read the [contract](../phase95g20/contract.md), [protocol](../phase95g20/abi.md) and [review results](../reports/phase-9.5-g-20/README.md#review-and-repairs). Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g20/inventory_split.py --diagnose
env -u NO_COLOR python3 -B phase95g20/channel_split.py
env -u NO_COLOR python3 -B phase95g20/verify_split.py
env -u NO_COLOR python3 -B phase95g20/live_split.py
env -u NO_COLOR python3 -B phase95g20/inventory_split.py
env -u NO_COLOR python3 -B phase95g20/review_split.py
env -u NO_COLOR python3 -B phase95g20/regressions_split.py
```

Use `verify_split.py --score` only after freezing the candidate. Add `--scored` to the four checks that follow it. The [terminal](../reports/phase-9.5-g-20/terminal_split.py), [boundary](../reports/phase-9.5-g-20/boundaries.py) and [leak](../reports/phase-9.5-g-20/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-20/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.19 checks

Read the [contract](../phase95g19/contract.md), [protocol](../phase95g19/abi.md) and [review results](../reports/phase-9.5-g-19/README.md#review-and-repairs). Use the pinned Rust binaries and temporary homes. Run from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g19/inventory_open.py --diagnose
env -u NO_COLOR python3 -B phase95g19/channel_open.py
env -u NO_COLOR python3 -B phase95g19/verify_open.py
env -u NO_COLOR python3 -B phase95g19/live_open.py
env -u NO_COLOR python3 -B phase95g19/inventory_open.py
env -u NO_COLOR python3 -B phase95g19/review_open.py
env -u NO_COLOR python3 -B phase95g19/regressions_open.py
```

Use `verify_open.py --score` only after freezing the candidate. Add `--scored` to the four checks that follow it. The [terminal](../reports/phase-9.5-g-19/terminal_open.py), [boundary](../reports/phase-9.5-g-19/boundaries.py) and [leak](../reports/phase-9.5-g-19/leaks.py) checks require those binaries. Run [timing](../reports/phase-9.5-g-19/quiet_check.py) after all other terminal checks exit.

## Phase 9.5G.18 checks

Read the [contract](../phase95g18/contract.md), [wire protocol](../phase95g18/abi.md) and [review results](../reports/phase-9.5-g-18/README.md#review-and-repairs). Use the pinned Rust programs and run these commands from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g18/inventory_find.py --diagnose
env -u NO_COLOR python3 -B phase95g18/channel_find.py
env -u NO_COLOR python3 -B phase95g18/verify_find.py
env -u NO_COLOR python3 -B phase95g18/live_find.py
env -u NO_COLOR python3 -B phase95g18/inventory_find.py
env -u NO_COLOR python3 -B phase95g18/review_find.py
env -u NO_COLOR python3 -B phase95g18/regressions_find.py
```

The coordinator uses `verify_find.py --score` after freezing the candidate. Add `--scored` to the four checks that follow. The [terminal](../reports/phase-9.5-g-18/terminal_find.py) and [leak](../reports/phase-9.5-g-18/leaks.py) probes require the scored programs. Run the [timing check](../reports/phase-9.5-g-18/quiet_check.py) after the other terminal suites exit.

## Phase 9.5G.17 checks

Read the [contract](../phase95g17/contract.md), [protocol](../phase95g17/abi.md) and [review results](../reports/phase-9.5-g-17/README.md#review-and-repairs). Use the pinned Rust programs and run these commands at the pilot root in fish. The server and project files are local fixtures.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g17/inventory_press.py --diagnose
env -u NO_COLOR python3 -B phase95g17/channel_press.py
env -u NO_COLOR python3 -B phase95g17/verify_press.py
env -u NO_COLOR python3 -B phase95g17/live_press.py
env -u NO_COLOR python3 -B phase95g17/inventory_press.py
env -u NO_COLOR python3 -B phase95g17/review_press.py
env -u NO_COLOR python3 -B phase95g17/regressions_press.py
```

The coordinator uses `verify_press.py --score` only after candidate freeze. Add `--scored` to the four checks that follow it. Run `env -u NO_COLOR python3 -B phase95g17/terminal_press.py` against the scored binaries. Run [the timing check](../reports/phase-9.5-g-17/quiet_check.py) after the other terminal suites finish. The [leak check](../reports/phase-9.5-g-17/leaks.py) also uses the scored release.

## Phase 9.5G.16 checks

Read the [contract](../phase95g16/contract.md), [protocol](../phase95g16/abi.md) and [review results](../reports/phase-9.5-g-16/README.md#review-and-repairs). Use the pinned Rust programs and run these commands at the pilot root in fish. The server and project files are local fixtures.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g16/inventory_scopes.py --diagnose
env -u NO_COLOR python3 -B phase95g16/channel_scopes.py
env -u NO_COLOR python3 -B phase95g16/verify_scopes.py
env -u NO_COLOR python3 -B phase95g16/live_scopes.py
env -u NO_COLOR python3 -B phase95g16/inventory_scopes.py
env -u NO_COLOR python3 -B phase95g16/review_scopes.py
env -u NO_COLOR python3 -B phase95g16/regressions_scopes.py
env -u NO_COLOR python3 -B reports/phase-9.5-g-16/paths.py
```

The coordinator uses `verify_scopes.py --score` on the frozen candidate and adds `--scored` to the four following Phase G.16 scripts. Run `env -u NO_COLOR python3 -B phase95g16/latency.py` after the other terminal suites finish.

## Phase 9.5G.15 checks

Read the [comparison contract](../phase95g15/contract.md), [window protocol](../phase95g15/abi.md) and [review results](../reports/phase-9.5-g-15/README.md#review-and-repairs). Use the pinned Rust builds and run the following from the pilot root in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g15/inventory_panes.py --diagnose
env -u NO_COLOR python3 -B phase95g15/channel_panes.py
env -u NO_COLOR python3 -B phase95g15/verify_panes.py
env -u NO_COLOR python3 -B phase95g15/live_panes.py
env -u NO_COLOR python3 -B phase95g15/inventory_panes.py
env -u NO_COLOR python3 -B phase95g15/review_panes.py
env -u NO_COLOR python3 -B phase95g15/regressions_panes.py
```

The coordinator runs `verify_panes.py --score` after freezing the candidate and adds `--scored` to the final four commands. Run `env -u NO_COLOR python3 -B phase95g15/latency.py` when the other terminal checks finish.

## Phase 9.5G.14 checks

Read the [mouse comparison](../phase95g14/contract.md), [action protocol](../phase95g14/abi.md) and [review outcomes](../reports/phase-9.5-g-14/README.md#review-and-repairs). Use the pinned Rust builds, tmux and the temporary server. The runner uses the [49-column revision](../phase95g14/revision_jump.py) for the public comparison.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g14/inventory_jump.py --diagnose
env -u NO_COLOR python3 -B phase95g14/channel_jump.py
env -u NO_COLOR python3 -B phase95g14/verify_jump.py
env -u NO_COLOR python3 -B phase95g14/live_jump.py
env -u NO_COLOR python3 -B phase95g14/inventory_jump.py
env -u NO_COLOR python3 -B phase95g14/review_jump.py
env -u NO_COLOR python3 -B phase95g14/regressions_jump.py
```

The coordinator uses `verify_jump.py --score` on the locked candidate and `--scored` for the last four commands. The separate `env -u NO_COLOR python3 -B phase95g14/terminal_jump.py` checks the scored binaries. Run `env -u NO_COLOR python3 -B phase95g14/latency.py` after the other terminal suites finish.

## Phase 9.5G.13 checks

Read the [comparison contract](../phase95g13/contract.md), [protocol](../phase95g13/abi.md) and [findings](../reports/phase-9.5-g-13/README.md#review-and-repairs). Start with the pinned Rust binaries and the local reference. The tests launch isolated projects and a fixture server.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g13/inventory_chain.py --diagnose
env -u NO_COLOR python3 -B phase95g13/channel_chain.py
env -u NO_COLOR python3 -B phase95g13/verify_chain.py
env -u NO_COLOR python3 -B phase95g13/live_chain.py
env -u NO_COLOR python3 -B phase95g13/inventory_chain.py
env -u NO_COLOR python3 -B phase95g13/review_chain.py
env -u NO_COLOR python3 -B phase95g13/regressions_chain.py
```

The coordinator uses `verify_chain.py --score` for the frozen candidate and `--scored` for the last four scripts. The score checks both version flags and uses the [second reserved cohort](../phase95g13/baseline-v2.json) after the version correction. The public observations are unchanged. Run `env -u NO_COLOR python3 -B reports/phase-9.5-g-13/save_as.py` to check the documented rename difference. After the other terminal runs finish, use `env -u NO_COLOR python3 -B phase95g13/latency.py` to measure the release.

## Phase 9.5G.12 checks

Read the [single-window contract](../phase95g12/contract.md), [worker protocol](../phase95g12/abi.md) and [review results](../reports/phase-9.5-g-12/README.md#review-and-repairs). The runner uses the pinned Red executables and temporary projects. Run these commands in order at the pilot root.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g12/inventory_bar.py --diagnose
env -u NO_COLOR python3 -B phase95g12/channel_bar.py
env -u NO_COLOR python3 -B phase95g12/verify_bar.py
env -u NO_COLOR python3 -B phase95g12/live_bar.py
env -u NO_COLOR python3 -B phase95g12/inventory_bar.py
env -u NO_COLOR python3 -B phase95g12/review_bar.py
env -u NO_COLOR python3 -B phase95g12/regressions_bar.py
```

Only the coordinator runs `verify_bar.py --score` on the locked candidate with the reserved cohort. Use `--scored` on the final four commands to verify that receipt. With other terminal suites finished, measure the verified release using `env -u NO_COLOR python3 -B phase95g12/latency.py`.

## Phase 9.5G.11 checks

The [inlay contract](../phase95g11/contract.md) compares terminal text and style against the original plugin. [The second baseline](../phase95g11/revision.py) keeps the invalid UTF-16 case from the first run as a separate check. Read the [worker protocol](../phase95g11/abi.md) and [review results](../reports/phase-9.5-g-11/README.md#review-and-repairs). Run these commands in order from the project root with both pinned Rust builds available.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g11/inventory_hints.py --diagnose
env -u NO_COLOR python3 -B phase95g11/channel_hints.py
env -u NO_COLOR python3 -B phase95g11/verify_hints.py
env -u NO_COLOR python3 -B phase95g11/live_hints.py
env -u NO_COLOR python3 -B phase95g11/inventory_hints.py
env -u NO_COLOR python3 -B phase95g11/review_hints.py
env -u NO_COLOR python3 -B phase95g11/regressions_hints.py
```

Only the coordinator runs `verify_hints.py --score` against the reserved cohort. Use `--scored` for the last four commands to check that receipt. After the terminal suites finish, run `env -u NO_COLOR python3 -B phase95g11/latency.py` on the verified build.

## Phase 9.5G.10 checks

Read the [reference lookup contract](../phase95g10/contract.md), [picker protocol](../phase95g10/abi.md) and [review](../reports/phase-9.5-g-10/README.md#review-and-repairs). The comparison uses the pinned Red binaries and isolated terminals. From the project root run these commands in order.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g10/inventory_refs.py --diagnose
env -u NO_COLOR python3 -B phase95g10/channel_refs.py
env -u NO_COLOR python3 -B phase95g10/verify_refs.py
env -u NO_COLOR python3 -B phase95g10/live_refs.py
env -u NO_COLOR python3 -B phase95g10/inventory_refs.py
env -u NO_COLOR python3 -B phase95g10/combined_refs.py
env -u NO_COLOR python3 -B phase95g10/review_refs.py
env -u NO_COLOR python3 -B phase95g10/regressions_refs.py
```

Only the coordinator runs `verify_refs.py --score` with the frozen candidate and reserved cohort. Pass `--scored` to the last five commands to use that receipt. Run `env -u NO_COLOR python3 -B phase95g10/latency.py` with the verified build after other terminal checks finish.

## Phase 9.5G.9 checks

Read the [comparison contract](../phase95g9/contract.md), [query protocol](../phase95g9/abi.md) and [review cases](../phase95g9/review.md). Use both original CLI profiles and a local fixture. From the pilot root in fish, run these checks serially.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g9/inventory_w.py --diagnose
env -u NO_COLOR python3 -B phase95g9/channel_w.py
env -u NO_COLOR python3 -B phase95g9/verify_w.py
env -u NO_COLOR python3 -B phase95g9/live_w.py
env -u NO_COLOR python3 -B phase95g9/inventory_w.py
env -u NO_COLOR python3 -B phase95g9/controls_w.py
env -u NO_COLOR python3 -B phase95g9/regressions_w.py
```

The coordinator alone runs `verify_w.py --score` on the exact candidate with the reserved cohort. Add `--scored` to the last four commands to use that receipt. Measure query typing after the terminal checks with `env -u NO_COLOR python3 -B phase95g9/latency.py`. See the [G.9 results](../reports/phase-9.5-g-9/README.md).

## Phase 9.5G.8 checks

Read the [comparison contract](../phase95g8/contract.md), [protocol](../phase95g8/abi.md) and [review cases](../phase95g8/review.md). Use the pinned Rust CLIs and run the following serially from the pilot root in fish. The 4,096-entry and truncation cases can take longer in the original debug build.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g8/inventory_z.py --diagnose
env -u NO_COLOR python3 -B phase95g8/channel_z.py
env -u NO_COLOR python3 -B phase95g8/verify_z.py
env -u NO_COLOR python3 -B phase95g8/live_z.py
env -u NO_COLOR python3 -B phase95g8/inventory_z.py
env -u NO_COLOR python3 -B reports/phase-9.5-g-8/terminal_v2.py
```

The coordinator alone runs `verify_z.py --score` on the frozen Git candidate and held-out cohort. Add `--scored` to the last three commands to use the scored receipt. The [second terminal driver](../reports/phase-9.5-g-8/terminal_v2.py) repeats the extra cases from [the original driver](../phase95g8/regressions_z.py) and waits for complete screen redraws after rapid key sequences. The original driver can capture rows from two different frames. With a verified build, run `env -u NO_COLOR python3 -B reports/phase-9.5-g-8/paging.py` to check each page separately. Run `env -u NO_COLOR python3 -B phase95g8/latency.py` after the terminal suites finish.

To recheck G.7 on G.8, run `phase95g7/verify_y.py`, then `phase95g8/previous_z.py` in place of the old live suite. Its 65-row rejection became a positive selection check. All 36 other cases still run. Follow with `phase95g7/regressions_y.py`. The previous checkpoint retains its original contract. See the [G.8 report](../reports/phase-9.5-g-8/README.md).

## Phase 9.5G.7 checks

Read the [document symbol contract](../phase95g7/contract.md), [protocol](../phase95g7/abi.md) and [review cases](../phase95g7/review.md). Use the pinned Rust CLIs. From the pilot root, run the builds and terminal checks serially in fish.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g7/inventory_y.py --diagnose
env -u NO_COLOR python3 -B phase95g7/channel_y.py
env -u NO_COLOR python3 -B phase95g7/verify_y.py
env -u NO_COLOR python3 -B phase95g7/live_y.py
env -u NO_COLOR python3 -B phase95g7/inventory_y.py
env -u NO_COLOR python3 -B phase95g7/regressions_y.py
```

The coordinator alone runs `verify_y.py --score` with the exact reviewed candidate and reserved cohort. Add `--scored` to the last three commands to check that receipt. Run `env -u NO_COLOR python3 -B phase95g7/latency.py` with other terminal work stopped. See [the results](../reports/phase-9.5-g-7/README.md).

## Phase 9.5G.6 checks

Read the [progress contract](../phase95g6/contract.md), [protocol](../phase95g6/abi.md) and [review cases](../phase95g6/review.md). Use the pinned Rust CLIs and run the following serially from the repository root in fish. The fixture and editor use temporary directories and a local stdio connection.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g6/inventory_p.py --diagnose
env -u NO_COLOR python3 -B phase95g6/channel_p.py
env -u NO_COLOR python3 -B phase95g6/verify_p.py
env -u NO_COLOR python3 -B phase95g6/regressions_p.py
env -u NO_COLOR python3 -B phase95g6/live_p.py
env -u NO_COLOR python3 -B phase95g6/inventory_p.py
```

Only the coordinator runs `verify_p.py --score` with the frozen candidate and reserved cohort. Add `--scored` to the last three commands to use that receipt. Run `env -u NO_COLOR python3 -B phase95g6/latency.py` after other terminal work finishes. See the [batch report](../reports/phase-9.5-g-6/README.md).

## Phase 9.5G.5 checks

Read the [contract](../phase95g5/contract.md), [grant and reply format](../phase95g5/abi.md) and [review cases](../phase95g5/review.md). Use the pinned Red checkout with its debug and release CLIs. From the pilot root in fish, run the builds serially.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g5/inventory_v.py --diagnose
env -u NO_COLOR python3 -B phase95g5/channel_v.py
env -u NO_COLOR python3 -B phase95g5/verify_v.py
env -u NO_COLOR python3 -B phase95g5/events_v.py
env -u NO_COLOR python3 -B phase95g5/regressions_v.py
env -u NO_COLOR python3 -B phase95g5/live_v.py
env -u NO_COLOR python3 -B phase95g5/inventory_v.py
```

The coordinator alone runs `verify_v.py --score` with the private cohort and exact frozen candidate. Add `--scored` to the last four commands to verify against that receipt. On an idle machine run `env -u NO_COLOR python3 -B phase95g5/latency.py`. The [report](../reports/phase-9.5-g-5/README.md) separates direct matches from event projections and the extra wrapped jump difference.

## Phase 9.5G.4 checks

Read the [comparison contract](../phase95g4/contract.md), [exit protocol](../phase95g4/abi.md) and [review adjustments](../phase95g4/review.md). Run the checks from the pilot root in fish, with both original CLI profiles and one Cargo build at a time.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g4/inventory_x.py --diagnose
env -u NO_COLOR python3 -B phase95g4/channel_x.py
env -u NO_COLOR python3 -B phase95g4/verify_x.py
env -u NO_COLOR python3 -B phase95g4/regressions_x.py
env -u NO_COLOR python3 -B phase95g4/live_x.py
env -u NO_COLOR python3 -B phase95g4/inventory_x.py
```

The current inventory extends G.3's restore check with a save and restart. Keep the G.3 read-only comparisons. The coordinator alone runs `verify_x.py --score` against the frozen candidate and follows with `--scored` on the last three scripts. Run `env -u NO_COLOR PYTHONPATH="$PWD/phase95g4" python3 -B phase95g4/latency.py` on an idle host. See [the batch report](../reports/phase-9.5-g-4/README.md).

## Phase 9.5G.3 checks

Read the [startup contract](../phase95g3/contract.md), [initial protocol](../phase95g3/abi.md) and [review changes](../phase95g3/review.md). The [frozen comparison](../phase95g3/baseline.json) needs both original Red CLI profiles. Work in the pilot root and keep Cargo builds serial.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g3/inventory_r.py --diagnose
env -u NO_COLOR python3 -B phase95g3/channel_r.py
env -u NO_COLOR python3 -B phase95g3/port.py
env -u NO_COLOR python3 -B phase95g3/verify_r.py
env -u NO_COLOR python3 -B phase95g3/regressions_r.py
env -u NO_COLOR python3 -B phase95g3/live_r.py
env -u NO_COLOR python3 -B phase95g3/inventory_r.py
```

Use the latest inventory for the current candidate. The G.2 check expected a failed session ready callback. The G.3 version requires clean-file restoration and preserves the other 12 plugin outcomes. For the [reviewed decision](../reports/phase-9.5-g-3/README.md), the coordinator runs `verify_r.py --score` once on frozen inputs, follows with `--scored` on the last three scripts and runs the latency check after other tests finish. Include the fixture directory in the Python import path.

```fish
env -u NO_COLOR PYTHONPATH="$PWD/phase95g3" python3 -B phase95g3/latency.py
```

## Phase 9.5G.2 checks

Read [the search agreement](../phase95g2/contract.md), [adapter contract](../phase95g2/abi.md) and [review adjustments](../phase95g2/review.md). The original Red profiles and reference checkout must match the [frozen baseline](../phase95g2/baseline.json). Run from the repository root, one Cargo build at a time.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g2/inventory_s.py --diagnose
env -u NO_COLOR python3 -B phase95g2/channel_s.py
env -u NO_COLOR python3 -B phase95g2/verify_s.py
env -u NO_COLOR python3 -B phase95g2/regressions_s.py
env -u NO_COLOR python3 -B phase95g2/live_s.py
env -u NO_COLOR python3 -B phase95g2/events_s.py
env -u NO_COLOR python3 -B phase95g2/inventory_s.py
```

G.1 expected `cool_search` to fail at registration. The G.2 inventory preserves the other 12 results and now requires a successful search, clear and repeat in K1. Use this inventory in place of the historical G.1 blocker check when testing current builds.

Only the coordinator runs `phase95g2/verify_s.py --score` against the frozen source. Follow with `--scored` on the four remaining checks, then `phase95g2/latency.py` without competing test runs. [The report](../reports/phase-9.5-g-2/README.md) separates keyboard replays, guest messages and native terminal outcomes.

## Phase 9.5G.1 checks

Read [the comparison agreement](../phase95g/contract.md), [the initial protocol](../phase95g/abi.md) and [the action revision](../phase95g/review.md). Run these from the repository root with the pinned Red checkout and both original CLI profiles. Use one local Cargo build at a time.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95g/diagnostics.py
env -u NO_COLOR python3 -B phase95g/channel_g.py
env -u NO_COLOR python3 -B phase95g/verify_g.py
env -u NO_COLOR python3 -B phase95g/regressions_g.py
env -u NO_COLOR python3 -B phase95g/live_g.py
env -u NO_COLOR python3 -B phase95g/inventory_g.py
```

The diagnostic test compiles a disposable worker with a separate Cargo target and records the first unrecognized event. The editor keeps generic load errors. The inventory runs the original plugin tests and workflows in isolated homes. Its expected blockers are recorded gaps. See [the results](../reports/phase-9.5-g-1/README.md).

Only the coordinator runs `phase95g/verify_g.py --score` on the frozen candidate. Follow with `--scored` on the regression, live and inventory scripts. Run `phase95g/latency.py` on an idle host. The optional `inventory_g.py --previous` uses the Phase F release pair saved under `.work/phase95g/phase-9.5-f-{editor,worker}` before installation.

## Phase 9.5F checks

Read the [controlled agent contract](../phase95f/contract.md) and [provider interface](../phase95f/abi.md). The [observer builder](../phase95f/build_f.py) exports the pinned Rust tree to temporary storage and adds a small binary that calls the public editor test entry point. The original checkout stays pristine. Use the recorded observer binaries for the frozen comparison. Rebuilding in a new directory may change debug hashes and requires a new reference receipt if they differ.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95f/channel_f.py
env -u NO_COLOR python3 -B phase95f/port.py
env -u NO_COLOR python3 -B phase95f/verify_f.py
env -u NO_COLOR python3 -B phase95f/regressions_f.py
env -u NO_COLOR python3 -B phase95f/live_f.py
```

Only the coordinator runs `phase95f/verify_f.py --score` on frozen inputs. Follow with `--scored` on the two additional suites and then `phase95f/latency.py` on an idle host. The [report](../reports/phase-9.5-f/README.md) distinguishes Rust tool comparisons, notification replay and terminal-only checks. No test contacts a live provider.

## Phase 9.5E checks

Read the [local service contract](../phase95e/contract.md) and [wire agreement](../phase95e/abi.md). The pinned CLI simulates clock advances and process events. Directory and search requests use explicit fixture replies. K1 runs real timers, disposable executables and temporary workspace queries. The [terminal checks](../phase95e/live_e.py) also run the unchanged Red templates.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95e/channel_e.py
env -u NO_COLOR python3 -B phase95e/port.py
env -u NO_COLOR python3 -B phase95e/verify_e.py
env -u NO_COLOR python3 -B phase95e/regressions_e.py
env -u NO_COLOR python3 -B phase95e/live_e.py
```

The coordinator alone scores the frozen candidate using `phase95e/verify_e.py --score`. Add `--scored` to the regression and live checks and run `phase95e/latency.py` after the builds finish. The current comparisons use the [renewed commitments](../phase95e/reserved-v2.json) and the original public results. See [the service report](../reports/phase-9.5-e/README.md).

## Phase 9.5D checks

Use the earlier batches' prerequisites and [the dialog agreement](../phase95d/contract.md). The Rust CLI runs the actual editor against keyboard steps. K1 receives terminal keys in disposable tmux sessions. Compare the visible dialog, submitted result, active file, revision, text and disk contents.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95d/channel_d.py
env -u NO_COLOR python3 -B phase95d/verify_d.py
env -u NO_COLOR python3 -B phase95d/regressions_d.py
env -u NO_COLOR python3 -B phase95d/live_d.py
```

The coordinator alone runs `phase95d/verify_d.py --score` against frozen inputs. Run the additional comparisons and live checks with `--scored`, then `phase95d/latency.py` on an idle machine. See [the report](../reports/phase-9.5-d/README.md) and [the review findings](phase95/FINDINGS.md#batch-d).

## Phase 9.5C checks

Use the [local package contract](../phase95c/contract.md), [protocol notes](phase95/PARITY.md) and the earlier batches' pinned tools. The Rust witness runs `plugin check` and `plugin try` in temporary homes. Run the following public checks from the repository root.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95c/port.py
env -u NO_COLOR python3 -B phase95c/verify_c.py
env -u NO_COLOR python3 -B phase95c/regressions_c.py
env -u NO_COLOR python3 -B phase95c/live_c.py
```

Only the coordinator runs `phase95c/verify_c.py --score` after freezing and checking all source hashes. Follow with `--scored` on the regression and live checks and then run `phase95c/latency.py`. Keep the held-out cohort outside Git. See [the package report](../reports/phase-9.5-c/README.md).

## Phase 9.5B checks

Use the previous batches' dependencies, including the pinned Red CLI pair. The [state contract](../phase95b/contract.md) defines the compared fields. Red runs a local Lua fixture in a fresh home per process. K1 runs that script in a terminal, selects a file by its stable identity and checks the visible result, current document revision and saved bytes.

```fish
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95b/channel.py
env -u NO_COLOR python3 -B phase95b/verify_b.py
env -u NO_COLOR python3 -B phase95b/regressions_b.py
env -u NO_COLOR python3 -B phase95b/events_b.py
env -u NO_COLOR python3 -B phase95b/live_b.py
```

The coordinator alone runs `phase95b/verify_b.py --score` on the frozen source. Follow with `--scored` on the regression, event and live checks and then `phase95b/latency.py`. The movement check requires one ordered callback per motion as well as the existing latency budget. [The report](../reports/phase-9.5-b/README.md) records coverage and exclusions.

The [new history pin](../phase95b/history.json) versions only the transaction implementation for cross-file ordering. The original expected values remain fixed. The [application Unicode adapter](../native/unicode.rs) adds whole-string width to the unchanged Phase 2 segmentation source. The keyboard and screen checks use this same archive.

## Phase 9.5A checks

See the [active roadmap](../ROADMAP.md), [compatibility register](phase95/coverage.tsv) and [batch agreement](../phase95/contract.md). This batch uses the original debug and optimized Red binaries from Phase 0. The Rust witness is the built-in `red plugin try --fixture ... --json` command. The K1 comparison uses actual terminal commands, checks unsaved state, reads the revision through another command and compares explicitly saved bytes.

Run these from the checkout root after staging the original [Red reference](../README.md#reproduce-on-this-mac) and building the [Phase 9 observer](#phase-9-checks).

```fish
env -u NO_COLOR python3 -B migration/phase95/inventory.py
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase95/wire.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase95/verify.py
env -u NO_COLOR python3 -B phase95/regressions.py
env -u NO_COLOR python3 -B phase95/live.py
```

Only the coordinator runs `phase95/verify.py --score` after freezing the candidate. Use `--scored` for the following regression and live runs. Finish with `phase95/latency.py`. Keep the reserved seed outside Git. An altered scored candidate requires a new cohort. See [the run record](phase95/runs/1.md).

The [transaction source mapping](../phase95/history.json) checks both the original Phase 4 hash and the version carrying plugin attribution. The historical test inputs and expected keyboard and rendering observations remain fixed. Recheck `phase4/check.py` and `phase4/lifetime.py` alongside the later suites when that dependency changes.

## Phase 9 checks

The [contract](../phase9/contract.md) covers the supported part of the Red 0.23.0 plugin API. See the [run ledger](phase9/PROGRESS.json) and [comparison supplement](phase9/PARITY.md). Use Apple Silicon macOS, the prerequisites below and the pristine Red reference. Run from the repository root in fish.

```fish
env -u NO_COLOR python3 -B phase9/build.py
env -u NO_COLOR python3 -B phase9/workers.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase9/check.py
env -u NO_COLOR python3 -B phase9/regressions.py
env -u NO_COLOR python3 -B phase9/live.py
```

The first command builds two disposable Rust observers. The second builds and tests the separate [Lua and Husk VM executable](../native/plugins/). The Phase 7 check builds the native editors. The Phase 9 checks exercise their real terminal commands, grants, ordered delivery, reload and failure recovery. The additional review cases use the observers directly.

Only the coordinator runs `phase9/check.py --score` on the reviewed source, followed by `phase9/regressions.py --scored`, `phase9/live.py --scored` and `phase9/motion.py`. The held-out seed lives outside Git. A changed candidate needs a fresh cohort. The [report](../reports/phase-9/README.md) identifies the exact build and results.

## Phase 8 checks

Start with the [Phase 0 reference](../README.md#reproduce-on-this-mac), the [Phase 7 toolchain](../src/cli/README.md#build-and-run), tmux and Python 3.11 or later. The [contract](../phase8/contract.md) defines the subset. The language adapter imports the application's K1 source. Red runs in separate temporary workspaces. Use the following from the repository root.

```fish
env -u NO_COLOR python3 -B phase8/build.py
env -u NO_COLOR python3 -B phase8/port.py
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase7/regressions.py
env -u NO_COLOR python3 -B phase8/check.py
env -u NO_COLOR python3 -B phase8/regressions.py
```

The Phase 7 check builds the four native editors. The Phase 8 check verifies their hashes, builds a matching [comparison driver](drivers/language/) for each and replays the [public observations](../phase8/visible.jsonl). Local formatter and language server fixtures run over pipes. The [regressions](../phase8/regressions.py) hold the initialize reply until the terminal confirms the edit, buffer change or save.

Only the original coordinator has the reserved seed. After review and a fresh Phase 7 build, run `phase8/check.py --score`, `phase8/regressions.py --scored`, `phase8/live.py` and `phase8/motion.py` with the same Python invocation. Changing the scored inputs requires a fresh cohort. The [report](../reports/phase-8/README.md) records the reviewed build and results.

## Phase 7 checks

With the original Phase 0 Rust binaries, tmux and the pinned tools installed, run these from the checkout root.

```fish
env -u NO_COLOR python3 -B phase7/check.py
env -u NO_COLOR python3 -B phase7/regressions.py
```

The [terminal harness](../phase7/harness.py) compares real terminal rows, the active file, dirty state, cursor, explicit errors and saved bytes. The [review probes](../phase7/regressions.py) also test aliases, incomplete paste delimiters, parent replacement and short writes. All files and homes are disposable. Frozen observations and comparison scope are in [the contract](../phase7/contract.md).

The coordinator can run `phase7/check.py --score` on the reviewed source with the original private seed. Follow it with `phase7/regressions.py --scored`, `phase7/smoke.py` and `phase7/pty_checks.py` using the same Python invocation. Those checks use the exact scored executables. See the [Phase 7 report](../reports/phase-7/README.md) for results.

## Source and test map

| Responsibility | Implementation | Verification |
| --- | --- | --- |
| Detached paste | [Paste](../src/paste/paste.k1) | [Phase 1](../phase1/README.md) |
| Graphemes and layout | [Text](../src/text/) | [Phase 2](../phase2/README.md) |
| Document text | [Storage](../src/storage/) | [Phase 3](../phase3/README.md) |
| Undo and saved state | [History](../src/history/) | [Phase 4](../phase4/README.md) |
| Key processing | [Editor](../src/editor.k1) | [Keyboard adapter](drivers/keyboard/README.md) |
| Frames and views | [Windows](../src/window.k1) and [UI](../src/ui/) | [Screen adapter](drivers/screen/README.md) |
| Syntax, search, formatting and LSP | [Language tools](../src/language/) | [Adapter and process protocol](../phase8/abi.md) |

The earlier phase directories, [specification](../specification/) and [verification](../verification/) keep their original entry points. [The adapter sources](drivers/) hold the pilot protocols and timing. [Layer assembly](layers.py) pairs earlier drivers with the same K1 source files compiled into the editor. The six paths in `candidate/storage/` are links because the Phase 4 reference checks the exact file names and hashes from Phase 3. The historical reports describe the source layout at the corresponding `phase-N` branch.

## Phase 6.5 checks

Once the Rust hosts and Unicode libraries for all phases are staged, use `env -u NO_COLOR python3 -B migration/verify.py` for the Phase 0–6.5 public regression run. The command runs the component suites sequentially and ends with an interactive terminal check. Keep the Phase 6.5 score tied to the original reviewed snapshot. Later sources use the public checks and their own fresh cohort.

The [architecture contract](phase65/contract.md) keeps the original comparisons and introduces two new sets of expected results. Each [keyboard](phase65/phase5.json) and [screen](phase65/phase6.json) receipt was frozen before implementation. The [additional review cases](phase65/review.py) have a [separate digest](phase65/review.json). The current code reconstructs the earlier hash map for unchanged sources. Phase 6 previously depended on the exact Phase 5 keyboard. That keyboard is now part of the implementation being evaluated, so its archived hash is checked against the Phase 5 report and its replacement runs both original protocols.

After staging the earlier [Rust reference](../README.md#reproduce-on-this-mac) and [Unicode archives](../phase2/README.md), run from the root.

```fish
env -u NO_COLOR python3 -B phase5/build.py
env -u NO_COLOR python3 -B phase6/build.py
env -u NO_COLOR python3 -B migration/phase65/check_categories.py
env -u NO_COLOR python3 -B migration/phase65/boundaries.py
env -u NO_COLOR python3 -B phase5/check.py
env -u NO_COLOR python3 -B phase6/check.py
env -u NO_COLOR python3 -B tests/preview.py
env -u NO_COLOR python3 -B scripts/test_complete_phase.py
```

The generated [Helix classification table](../src/editor/categories.k1) has one entry per class transition. [The generator](phase65/categories.rs) enumerates Unicode scalars with the locked Rust compiler and regular expression tables. [The check](phase65/check_categories.py) rebuilds the table and compares every byte. The runtime K1 code looks up the class without a new native call.

The checker builds the application and the selected driver together in fresh directories. The two adapters share [wire framing](drivers/wire/io.k1). Debug, optimized, sanitizer and Clang ASan builds must agree with both Rust profiles.

On the original coordinator machine, after freezing the reviewed snapshot, run the following commands. Historical reserved cases count as regressions. The additional reserved cases require the Phase 6.5 seeds outside Git. Use a fresh cohort for a changed candidate.

```fish
env -u NO_COLOR python3 -B phase5/check.py --score
env -u NO_COLOR python3 -B phase6/check.py --score
env -u NO_COLOR python3 -B phase5/terminal.py
env -u NO_COLOR python3 -B phase6/terminal.py
env -u NO_COLOR python3 -B phase5/measure.py
env -u NO_COLOR python3 -B phase6/measure.py
```

The new checks write `public-65.json` or `verified-65.json` under the corresponding `.work/phaseN/` directory. Timing and terminal checks use the scored binaries. Original reports and reference traces remain unchanged.
