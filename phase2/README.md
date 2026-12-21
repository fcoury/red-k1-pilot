# Text coordinates and layout

This trial measures the [Phase 2 contract](contract.md) independently from the [paste component](../candidate/paste.k1). It does not modify the installed editor.

## Reproduce

Run from the top of the pilot checkout on Apple Silicon macOS. Use the [pinned toolchain and Red worktree](../README.md#reproduce-on-this-mac). If `.work/target-red/` is absent, run `env -u NO_COLOR python3 -B verification/build.py` first to build Red's locked dependencies.

```fish
env -u NO_COLOR python3 -B phase2/build.py
env -u NO_COLOR python3 -B phase2/reference_tests.py
env -u NO_COLOR python3 -B phase2/check.py
env -u NO_COLOR python3 -B phase2/regressions.py
env -u NO_COLOR python3 -B phase2/show.py
env -u NO_COLOR python3 -B phase2/show.py --width 5 "hello world"
```

The example prints K1's caret map and rendered rows only after they match Rust. It walks actual grapheme boundaries. Red's raw ASCII indexing and cursor movement differ inside CRLF.

- [build.py](build.py) stages the pinned Rust modules, six buffer methods and a small Rust test driver. The original crates are built by Cargo with Red's lock file. The driver uses those libraries directly. [reference_tests.py](reference_tests.py) runs the original tests for the staged modules.
- [check.py](check.py) builds fresh copies of the K1 module with the Unicode bridge. The release trial uses optimized versions of both. Debug and sanitizer trials use the debug bridge. Builds and logs stay under `.work/phase2/`.
- On the pinned toolchain the K1 sanitizer flag loads the runtime, but the binary has no ASan load or store hooks. [asan.py](asan.py) also builds an instrumented executable from K1's LLVM output with Apple Clang 21. It marks every emitted function for AddressSanitizer, drops one unsupported optimization attribute, and checks for load and store hooks. Coverage excludes the precompiled Rust and K1 runtime libraries.
- The [visible generator](cases.py) and [comparison code](harness.py) are frozen with the [revision 2 reference hashes](baseline-v2.json). The [original reference](baseline.json) remains as evidence of the first freeze. Both references ran twice per profile. Revision 2 checks the mandatory timer before excluding its numeric value and preserves wide column results. [Regression checks](regressions.py) are separate from the frozen matrix.
- [show.py](show.py) is for inspection. It displays unwrapped column positions and wrapped caret positions separately. Use `--grapheme` for the alternate wrapping policy.

## Coordinator scoring

Only after fixing the source revision, completing independent review and verifying the public suite, run the following commands on the original coordinator machine.

```fish
env -u NO_COLOR python3 -B phase2/check.py --score
env -u NO_COLOR python3 -B phase2/regressions.py
env -u NO_COLOR python3 -B phase2/measure.py
env -u NO_COLOR python3 -B benchmarks/text_storage.py
```

The private seed lives outside Git. The repository contains commitments and case IDs. Missing private data stops the score. Keep the first valid timing run. A changed implementation requires new reserved cases. The benchmark includes construction of a new index for each batch. The results apply to repeated lookups on a single revision. They do not establish performance for an isolated lookup or the whole editor.

## Port boundaries

| Responsibility | Owner |
| --- | --- |
| Exact UTF-8 and UTF-16 boundaries, clamped scalar positions, document lines | K1 |
| Raw extended grapheme endpoints, raw cluster widths and Unicode break opportunities | [Temporary Rust ABI](unicode.rs) wrapping unicode-segmentation 1.13.3, unicode-width 0.2.1 and unicode-linebreak 0.1.5 |
| Tab stops, controls, coordinate conversion, cursor movement, row breaks, rendered text and hit testing | K1 |
| Rust baseline | The pinned Red, Ropey and Husk implementations in [oracle.rs](oracle.rs) |
| Document storage, edits, history, LSP transport and rendering to a terminal | Existing Rust editor, outside this trial |

The bridge accepts borrowed input and aligned caller-owned output. It never retains either pointer. Keep the Rust dependency visible until a replacement Unicode provider passes the same cases. The public comparison can be run without access to reserved inputs.
