# G.7 independent review

The 14 visible journeys, 20 additional journeys and 37 native checks passed on draft `c95c389`. Two independent readers probed both original profiles and the frozen debug and release editors. Each tried to refute the other's results. The coordinator reproduced all material differences. No reported behavior was refuted. The [extra comparisons](regressions_y.py) exercise the repairs outside the frozen cohort.

| Finding | Reproducer and outcome | Repair |
| --- | --- | --- |
| Fuzzy ranking | With `a_x_b` before `a_b`, filtering by `ab` selected the first row in K1 and the second in Red. `foobar` and `FooBar` with `fb` showed the same issue. | Apply a bounded score-only adaptation of SkimMatcherV2 to document symbols. Keep the original row index for selection and ties. Test both examples and 24 additional input sets. |
| Icon settings | Quoted keys were ignored. A quoted comment stopped startup. A mixed-case key or a 65-byte override stopped plugin loading. Red uses canonical lower-case keys and fits glyphs in two cells. | Parse supported quotes and comments, ignore noncanonical keys, align host and worker byte limits and clip the visible icon by display cells. |
| Annotation layout | A multiline function signature prevented opening the picker. A long annotation obscured the target coordinate. | Make common line breaks and tabs safe in annotations. Reserve space for the coordinate before displaying the annotation. Continue rejecting terminal controls. |
| Visible rows | At 80 × 24, Rust showed seven results and K1 showed eight or nine. | Use the Red result capacity for symbol pickers. Retain the pilot's one-line preview and existing K1 dialog layout. |
| Trailing empty line | A zero-length range at line 1 of `foo\n` failed the K1 picker. Red displayed 2:1 and landed at 1:1. | Keep the displayed LSP position and clamp the jump to the last navigable line. |
| Lost server | Disconnecting after a validated picker opened prevented a jump. Rust still landed at 7:4. | Require the server while fetching. After validation, require the original command, document, revision, epoch and chosen target. |

Sources include [Red's picker](../reference/src/ui/picker.rs), [document symbol normalization](../reference/src/editor.rs#L25696), [the original Lua callback](../reference/plugins/lsp_symbols.lua#L270) and fuzzy-matcher 0.3.7 ([MIT notice](../native/FUZZY-MATCHER-LICENSE)). The [symbol scorer](../src/plugins/symbol-score.k1) is K1. No additional runtime dependency is required.

The early host also accepted a control character in a server-provided name. Validation now rejects unsafe display text before it reaches Lua. The pilot intentionally suppresses late pickers after cancellation and departure even when Rust can still display them. Only the active file and a user-selected, validated target are in scope.
