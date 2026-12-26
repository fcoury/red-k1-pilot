# Phase 9.5G.36 · Lua value helpers

**All 25 `util.*` rows are verified for the pinned Lua API.** The [schema](../../reference/src/plugin/host_api.json#L241) lists these helpers for both load time and handler time. No Husk binding is declared. No shared host call, event or other helper advanced.

## Fresh evidence

Each [public observation](../../phase95g36/visible.jsonl) is keyed by helper, phase and outcome. [The probes](../../phase95g36/probes.py) run in separate packages. The [driver](../../phase95g36/check_helpers.py) uses Red's CLI and the real K1 terminal. It checks command registration, observable return values, errors, dirty state and file bytes. The [reviewed baseline](../../phase95g36/baseline-v2.json) binds each input and result to its key.

| Per editor build | Load | Handler | Total |
| --- | ---: | ---: | ---: |
| Public value vectors | 25 | 25 | 50 |
| Expected helper exceptions | 17 | 17 | 34 |
| Fresh reserved probes | 25 | 25 | 50 |
| **Total** | **67** | **67** | **134** |

Both Rust profiles agreed twice. [All 536 comparisons](verified.json) passed across debug, release, sanitizer and ASan editors using both worker profiles. No skips. The [29 existing Phase C regressions](../../phase95c/regressions_c.py) also matched on each build, totaling 116 fresh comparisons. The other eight helpers exercise absence, fallback or invalid values without requiring an exception. K1 intentionally hides raw VM diagnostics. The error checks compare the phase of failure and whether registration succeeded.

## Review

- **Return count.** A guest returning no values could pass a nil check. Check both the count and the value for missing fields and discriminators.
- **Mutation.** Retain original child references before the call. Check source elements after the last operation, including an empty slice and a filter removing nothing. Confirm in-place extension, shallow references and self-extension.
- **Failure attribution.** A bad helper returning a function could fail during JSON serialization and appear to raise correctly. Discard any unexpected return and encode a constant success marker instead. Red's diagnostic must originate in its value helper code.
- **Falsification.** The comparator rejected six altered observations. A disposable deep-copy substitution changed the expected shallow identity. The repaired probes also rejected 56 guest mutations per editor build, including unserializable returns, lost aliases, late source changes and wrong return counts. Both independent readers rechecked the repairs. The original public observations remained byte-identical. Only the final reserved cohort was scored.

## Reuse and limits

The editor and worker sources and all six [binary hashes](../phase-9.5-g-35/earlier.json) matched G.35. The Lua helper files matched byte for byte. The [score receipt](verified.json) links the prior evidence by hash. G.35's 188 earlier scripts, native tests, leak and timing results were reused. Its [known timing and rendering limitations](../phase-9.5-g-35/README.md#earlier-suites) still apply. No new build, installation or latency claim was needed.

Production changed +0/−0 lines. Tests and tools changed +355/−0, including 189 probe lines and 166 adapter lines. The G.35 editor and worker remain installed. For rollback use the G.35 register and evidence. See the [reproduction commands](../../migration/README.md#phase-95g36-checks) and [run 42](../../migration/phase95/runs/42.md).
