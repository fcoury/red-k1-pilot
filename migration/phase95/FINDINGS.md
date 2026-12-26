# Findings

## Batch G.36

Reviewers showed that no return could masquerade as nil, mutation could escape when the expected and actual values shared a parent, and a JSON failure could masquerade as a helper exception. [Run 42](../../reports/phase-9.5-g-36/README.md) isolated those outcomes and checked the repairs against the original public results. Production stayed unchanged.

## Batch G.35

The draft sorted names using ASCII and trusted an array that the guest could mutate in place. The comparator also mistook literal filename characters for UI delimiters. [Run 41](../../reports/phase-9.5-g-35/README.md) corrects all three. Hidden files, links, and automatic reveal beneath a subdirectory remain outside this read-only root view.

## Batch G.34

**Fixture only.** The launcher requires a private root under `/private/tmp` and rejects `.git/config`. The initial draft accepted a replacement repository or linked exclude file, hid a trailing notice and blocked an ordinary command that shared a name. The first screen reader also ignored unexpected rows. [Run 40](../../reports/phase-9.5-g-34/README.md) records the reproductions, corrections, remaining limits and rollback.

## Batch G.33

In the first draft, `qx` could edit behind the closing view and retire the worker. The 64-entry cap also hid earlier edits, and duplicate filenames collapsed the guest's file count. [The reviewed fixes](../../reports/phase-9.5-g-33/README.md) keep modal ownership through close, reuse the existing history limit and distinguish external files. The second observation format records line numbers and blank changes and distinguishes edit text from unsupported hints.

## Batch G.32

Rust's exit callback reads the latest picker items. With a query change after export it reopened the newer result. The pilot retains the displayed export. The first reader also missed rows beside wide and combining characters. [Version 2](../../phase95g32/contract.md) anchors to the physical root and checks the row count.

## Batch G.31

A rejected panel field containing an integer above Lua's signed range prevented an otherwise valid session from reopening. The [repair](../../reports/phase-9.5-g-31/README.md#review) removes invalid panel metadata from the opted-in session response. The host still validates its original snapshot.

## Batch G.30

The first worker accepted a duplicate Ctrl-E alias with a nonbreaking space. It also ignored a competing F9 entry using Red's id alias. The initial repair denied ungranted unrelated aliases too. Both reviewers verified the final repair with malformed and legitimate guests. See [reproduction and results](../../reports/phase-9.5-g-30/README.md#review-and-repairs).

## Batch G.29

Rust included its temporary preferences in an ignored-file search. K1 intentionally excluded the private file. Retain a separate disclosure check. Two layout regressions hid the filter shortcuts or truncated the result limit at small sizes. The first draft stored visibility next to the native stamp. The repair also includes both flags in the stamp. See [review evidence](../../reports/phase-9.5-g-29/README.md#review-and-repairs).

## Batch G.28

The draft could expose ignored files when a nested rule came from a lower-priority source, a rule file began with a UTF-8 byte order mark, or a nested repository used its own Git excludes. Alt-H could overwrite a masked literal preference. The first repair changed how legacy scans interpreted negation. Both reviewers checked the final scope using temporary projects. See [evidence and limitations](../../reports/phase-9.5-g-28/README.md#review-and-repairs).

## Batch G.27

The first draft skipped the bounds check for zero. Growing a 10-row terminal to 26 rows at the bottom of 44 matches then opened line 44 instead of 41. Wheel steps now pass through the same bounds check as keyboard pages. Both Rust profiles panicked when an oversized margin left inverted bounds after growing a short list. K1 keeps the last available result selected in that case.

The settings reader missed quoted names and rejected signed zero. Normalize the supported wheel key before duplicate detection. A pending Vim g also needs to keep the wheel out of the panel until the second key arrives. See the [retained checks](../../phase95g27/review_wheel.py).

The K1 Vim subset already stayed in Normal on v in G.26. Both Rust and K1 keep their prior mode during scrolling. A separate Helix control verifies that K1 preserves actual Select mode. Full Vim Visual mode and additional Rust keymap prefixes remain outside this batch.

## Batch G.26

An invalid control or high byte inside an unfinished mouse report returned the remaining bytes to the ordinary key decoder. Both reviewers reproduced a carriage return opening a result and a NUL inserting the suffix into an unsaved buffer. K1 now drains the damaged report. The [review cases](../../phase95g26/review_click.py) check both contexts, recovery of the next command, embedded mouse reports, bracketed paste and cancellation.

The original status-line click can defocus a panel. The pilot limits panel hits to its visible rectangle and preserves editor ownership outside it. Clicking the title or an empty panel cell focuses the list without selecting a different match.

## Batch G.25

Both reviewers reproduced a wrong-row open after Ctrl-J or Ctrl-K. The [decoder](../../src/cli/input.k1) now moves on those keys in the panel and handles Ctrl-G as first row. Plain CSI-u Enter activates the match. Modified Enter stays inert.

The draft missed CSI-u Escape and Ctrl-C during a pending open. It also consumed a rapid Escape followed by p as a preview shortcut. The panel has no preview shortcut, so it consumes that ambiguous pair as Escape and never forwards p into editing. Keep the panel decoder during an outstanding request under the resize prompt. See the [paired controls](../../phase95g25/review_activate.py).

Rust can open a changed file or a new buffer for a missing path. The pilot applies the existing safety checks to both picker and panel opening. A new query that lacks the exported ID leaves the old list visible and the row inert.

Under load the shared history fixture could publish a partial search after four polls. The [test helper](../../src/plugins/project-history-tests.k1) now checks that each call advances the byte offset, and only closes the scan when the file is exhausted. The original 42-row panel test passes even when each poll yields after one row. A 65-match test also catches the previous 49-row maximum.

## Batch G.24

Both reviewers reproduced four issues. At 120 columns the list covered the active vertical split. The [window manager](../../src/window.k1) now reserves its width before laying out the panes. An Enter or split followed by a queued cancellation could publish the target and history. [Submission](../../src/plugins/dialog-host.k1) now checks unread picker events first.

Guest changes to math.type or string.lower could admit a fractional row or a duplicate Ctrl-Q. The guest receives separate standard library tables. Close also acknowledged an unexpected message. The worker rejects extra effects and drops messages on a failed export. The [review probes](../../phase95g24/review_panel.py) exercise the same failures through real terminals.

The first reserved run exposed a hidden title in short windows. The panel existed behind the picker. Reserving the first row and sharing the picker border with shortcuts when necessary keeps both titles, the result count and the active row visible. Retained six independent window sizes and renewed the [reserved projects](../../phase95g24/baseline-v2.json).

Rust can export incomplete rows. K1 consumes Ctrl-Q during an unsettled turn and waits for another keypress once results settle. This preserves the last acknowledged snapshot.

## Batch G.23

Both reviewers reproduced incorrect Ctrl-F and Ctrl-B paging after hiding the preview and an extra preview line on a short screen. The [review cases](../../phase95g23/review_preview.py) cover rapid selection and resizing across the height and width thresholds.

The worker accepted extra descriptor fields, a missing badge refresh without Alt-R and sparse item lists. K1 retained its own result rows and locations. The first repair also rejected valid metadata on a legacy callback. The [channel probes](../../phase95g23/channel_preview.py) now distinguish that metadata from a malformed preview update. See the [report](../../reports/phase-9.5-g-23/README.md#review-and-repairs).

## Batch G.22

Both readers reproduced a private-state exposure in `897516d`. Moving the loaded file and replacing it with identical bytes could cause a successful preference write to drop the original scanner exclusion. The private storage path now checks the loaded identity before replacement. The [review tests](../../phase95g22/review_literal.py) cover that guard through toggling and through ordinary project history saves.

The draft also retired a healthy worker on a failed preference save and miscounted visible rows without a split grant. The repair cancels a rejected toggle cleanly and reserves space for actions when paging. The inherited Rust BOM failure is recorded separately in the [report](../../reports/phase-9.5-g-22/README.md#review-and-repairs).

## Batch G.21

Both reviewers confirmed that a second Ctrl-L after draft recovery could leave the wrong row selected. They also reproduced clipped full-width queries, unwanted replacement characters for tabs and zero-width marks, and inconsistent validation of malformed history for whitespace-only queries. The [review cases](../../phase95g21/review_recall.py) distinguish navigation from a new draft and cover both visible and stored text. Rust accepts the malformed state in that last case. K1 refuses it under the [history contract](../../phase95g21/abi.md).

The keyboard shortcut reads Rust’s editor history, separate from the Lua action of the same name. Only Enter populates the picker list. The [report](../../reports/phase-9.5-g-21/README.md#review-and-repairs) records the privacy choice, inherited display issues and repairs.

## Batch G.20

Two readers challenged `999be46`. Both confirmed that creating a distinct pane moved the source viewport too soon and that a Lua callback could change retained results. The host rejected a changed location, but the action saw the modified item. The worker now snapshots rows before invoking Lua. A 500-row test exposed the ordinary dialog copy limit. The worker now honors the existing 2 MiB project budget for that snapshot.

The [review suite](../../phase95g20/review_split.py) also covers an off-by-one PageDown stride and different scroll positions in short horizontal destinations. See the [repair evidence](../../reports/phase-9.5-g-20/README.md#review-and-repairs).

## Batch G.19

Both reviewers reproduced these cases on `a7ac183`. See the [review probes](../../phase95g19/review_open.py) and [report](../../reports/phase-9.5-g-19/README.md#review-and-repairs).

- **Line endings.** Search counts LF-delimited rows. A logical editor row can also end at a bare CR, VT, FF, NEL or Unicode separator. Rust clamps a verified byte offset to that row, keeping the non-LF terminator as a cursor stop. The draft rejected a valid result. G.19 applies this conversion only to a verified project match.
- **Numeric types.** A Lua callback could replace a column with an equal-valued float. The worker now checks integer types as well as field equality. The host still validates the exact selection, coordinates and direction.
- **Inherited failure.** The byte regex `(?-u:\x9f)orchid39` can start inside `ß` in `hello ßorchid39`. Rust recorded history then exited with status 101. K1 checks the source and editor-relative UTF-8 boundaries, rejects the invalid opening without changing history and accepts a subsequent valid choice.

## Batch G.18

Two independent readers reproduced these problems on `dc502b9`. See [the review cases](../../phase95g18/review_find.py) and [results](../../reports/phase-9.5-g-18/README.md#review-and-repairs).

- **Search semantics.** `^$` missed empty lines. `\x41mber` matched lowercase text and `\S+mber` missed uppercase text. The draft tested the source spelling for uppercase letters. Red derives smart case from parsed regex literals. Use the same line matcher, including zero-width ranges and rejection of embedded newlines.
- **File visibility.** The scanner missed nested exclusions, repository-local excludes and internal `**` components. Resolve rules from open directory descriptors, scope them to each subtree and expire them on ascent.
- **Private state.** The configured path alone failed after a rename. Track the descriptor identity at load and after successful atomic replacement. Reject it on enumeration and read.
- **Protocol.** Invalid fields could survive until the worker saw EOF. Require the response to fail immediately on that same turn. A later stream error cannot count as rejection.
- **Display.** Long paths crowded out the matching text. Check the actual selected line at terminal width, including cases where the clipped path cannot be parsed into fields.

The 512 KiB per-file limit still omits some Rust matches. See [the documented scope](../../src/cli/README.md#project-search-permission).

## Batch G.17

**Split background follow-up.** A light terminal exposed a cream stripe through the dark editor. K1 cleared the lower bar’s background and let the terminal choose the divider background. Rust painted both in the editor theme. The original full-screen tmux captures missed this because ANSI colors carry across newlines. A row without a background escape may inherit the previous row’s color.

The [row-level check](../../tests/split_colors.py) captures each bar and divider independently, before and after resizing. Run `env -u NO_COLOR python3 -B tests/split_colors.py` after building both binaries in `bin/`. Both split directions must use `#101014` in the dark theme and `#faf8f7` in the light theme.

The [review cases](../../phase95g17/review_press.py) reproduce the failures on draft `072b37c`. See [the evidence](../../reports/phase-9.5-g-17/README.md#review-and-repairs).

- After a cross-file click in Insert, the draft grouped typed characters at the destination’s old cursor. Rust undoes one character at a time from the actual typing position. Rebasing on the first jump alone fails when the next click moves the cursor again.
- In two views of the same file, typing `A`, pressing Enter, clicking the other filename and pressing Escape could delete the clicked line. A counted insertion could also repeat there. Record the generated row, check the whitespace and cancel outstanding repetition when admitting the press.
- Preserve the original Insert entry for Escape and permit an end-of-line cursor while still inserting. Returning to that position in Normal mode instead clamps to the last grapheme.
- Both readers reproduced differences that protect the user’s changes. Keep source edits undoable on departure, ignore a cross-file press during a pending deletion and withhold stale actions until a fresh outline arrives.

## Batch G.16

Both readers confirmed three issues. See the [review cases](../../phase95g16/review_scopes.py) and [evidence](../../reports/phase-9.5-g-16/README.md#review-and-repairs).

- Replacing a parent directory with a link before `:e!` redirected the document read in Rust and the draft. Both then sent the outside text to the language server. G.16 rejects that read and leaves the previous buffer intact. The [native path test](../../reports/phase-9.5-g-16/paths.py) also exercises the component-by-component fallback.
- A burst of moves followed by `:close` or `:bn` could deliver a queued cursor event against a newer window snapshot. The worker then rejected the outdated update and lost the surviving trail. The editor checks the event’s original binding before delivery.
- Reloading unchanged bytes reset each view to line 1 in K1. Red kept independent cursor positions. G.16 now requests a fresh outline while preserving both views for unchanged text.

On initial lookup failure both editors show only the file. A failed refresh after a successful lookup can leave an old symbol visible, even after deleting its definition. This is inherited from the original guest. The read-only grant cannot use such a label to move the cursor.

## Batch G.15

Both independent readers reproduced two earlier split-view differences. They are easier to see after reserving a header row. See the [review cases](../../phase95g15/review_panes.py) and [results](../../reports/phase-9.5-g-15/README.md#review-and-repairs).

- At 80×17, move down 15 lines in the lower pane of a horizontal split. With six document rows, the top and bottom scroll margins overlap. The draft put line 16 on the third row. Rust put it on the fourth. The terminal now performs the extra bounds checks when it expands a counted motion and when focus or dimensions change.
- With two files in a split, move down in the second file, replace it with the first file, change focus and return to the second file. The draft restored the second file at line 1. Red remembers the last departure per file and leaves both visible cursors independent on a focus change.

Save As retains the earlier documented difference. Rust can defer new names until a symbol callback, even with no provider. K1 updates all visible views of the renamed file immediately.

## Batch G.14

Two independent readers reproduced stale clicks during resize. A pending reply could jump behind the resize prompt because K1 kept the previous usable dimensions. A mouse report split across that prompt could also finish against a different view. Retire both on resize and consume the remaining bytes of a stale report.

The coordinator substituted another valid ID for the visible parent, then returned a matching destination for a hidden function. The draft jumped to line 9. Validating the current ordered ancestry and names closes this gap even if both declarations have the same name. Keep the [three substitutions](../../phase95g14/peer_jump.py) in the live checks.

The behavior review found that Escape after an Insert-mode click moved one column left. Preserve the insert entry state on a press. Clear a standalone count and preserve a pending delete operator. The pilot’s Vim model still lacks Visual and Visual Line, so its pre-press mode differs from Red. See [review outcomes](../../reports/phase-9.5-g-14/README.md#review-and-repairs).

## Batch G.13

The two [independent reviews](../../reports/phase-9.5-g-13/README.md#review-and-repairs) found differences during saves, configuration and theme selection. Keep the last painted trail while the original plugin waits for a new outline on a same-file save. Accept quoted and spaced keys in the icon override table.

The theme preview needs to know if the guest has received an outline. An empty successful result counts. A request still in flight does not. Test a return to an already visited file because the guest can render its cache without a new request.

The generic CLI smoke test looked for the product name, so a stale phase number passed. Check the exact output of both `--version` and `-V` on the built editor before freezing a new candidate. Keep this check specific to the current release so earlier public journeys can still run on later versions.

## Batch G.12

Two independent readers tested [the breadcrumb draft](../../reports/phase-9.5-g-12/README.md#review-and-repairs). A split could replace the surviving window's cached trail. Switching files could also change the top visible line near EOF, even though the caret stayed in the expected place. Keep separate cached trails and check the first and last visible rows after switching back.

Reload could invalidate an in-flight ready response without triggering a fresh one. The worker now listens for a same-file reload and republishes against a new view. It also keeps path changes local to the renamed document. Rust can keep a stale filename after Save As with symbol lookup enabled and no provider. The pilot displays the new filename.

Further checks caught a false ellipsis for Arabic lam-alef, an incorrect concrete icon color during theme preview, missing support for quoted or spaced table names, eight-digit Unicode escapes and an overly restrictive path-component limit.

## Batch G.11

The [draft](../../reports/phase-9.5-g-11/README.md#review-and-repairs) missed an activation request for an empty plugin configuration table. It also omitted the final Insert row, collapsed standalone zero-width characters and hid hints after horizontal or search scrolling. Include the final displayed row in the range, use display cells for clipping and refresh only the hint owner on silent view changes.

A 65,533-byte label passed the input budget, then exceeded the decoration budget after Lua added four bytes. The worker now trims the longest formatted label at a whole grapheme. The plugin remains active and a later edit receives fresh hints. Raw labels over the aggregate input limit still trigger a safe retry.

## Batch G.10

The [review probes](../../phase95g10/review_refs.py) add cases that passed through the initial comparisons. In draft `043f4d0`, typing a dot could promote a nested result above the first root file. An uppercase query could also select a lowercase file. Preserve the explicit filename and parent and check smart case before ranking.

Alt-P dismissed the picker and F4 left its preview visible. Both shortcuts now toggle the preview in all three symbol pickers. An application-defined picker action still wins.

During indexing, a timeout response closed the picker, and numeric and text forms of one token could prolong the wait. A burst of progress events could also block access to the reply. The [report](../../reports/phase-9.5-g-10/README.md#review-and-repairs) describes the fixes, separate-owner constraint and remaining malformed-input difference.

## Batch G.9

The draft `0716e79` passed all 15 visible journeys. Two independent readers tested and cross-checked additional keyboard, column and lifecycle cases. The coordinator reproduced the [findings](../../phase95g9/review.md) and integrated one repair round at `34579ea`.

- **Input.** Distinguish Ctrl-J from Enter in the symbol picker. Use Ctrl-J/K to move and Ctrl-D/U to page. A Backspace on an empty query still invokes the original change handler.
- **Columns.** Workspace rows use the widest filtered label and annotation. Preserve the annotation before clipping the path hint. The document picker retains its coordinate priority.
- **Cancellation and failure.** Rust can discard late answers without sending a cancellation message. K1 cancels the server request as well. Keep raw server errors out of the worker because they may contain paths outside the authorized set. Both hosts can search again after an error.

## Batch G.8

Two independent readers tested `2e5dc1a` against the original in both profiles and tried to refute each other's results. The coordinator reproduced the material findings. One repair round produced `924279f`. See [the review](../../phase95g8/review.md).

- **Navigation after exit.** A helper that inherited the worker stream could submit an otherwise correct location after the registered process exited. Both the small and incremental picker now require a live owner to navigate.
- **Counts.** The first loading label for a 4,097-row response incorrectly announced 4,096. Only the subsequent progress counts should use the capped number.
- **Paging.** Page Down had no effect and moving up immediately after scrolling shifted the whole viewport. The symbol picker now keeps its scroll position while the selected row remains visible.
- **Large labels.** The worker could reject a set of valid display rows because copying the full Lua records cost more than the wire representation. A bounded private copy now accommodates both the 64-row and 65-row cases.

## Batch G.7

Independent review of `c95c389` found selection, configuration and lifetime differences after all 14 visible cases passed. Each reader tested the other's cases and the coordinator reproduced them. One repair round produced `3aff92e`. See [the review](../../phase95g7/review.md).

- **Selection.** Four coarse match categories tied labels with different gap and word-boundary scores. Enter could jump to the wrong row. The document symbol picker now ranks these matches while retaining source indices.
- **Text and layout.** Clip icons to two cells, support quoted settings and comments, and preserve the position when annotations overflow. Safe multiline details now fit on a single line. A final empty LSP line can be displayed while navigation clamps to the last editable line.
- **Ownership.** An unanswered request needs a live server. An already validated picker needs the same active file, command and revision. Closing the server after validation no longer prevents a jump. Escape or leaving a file invalidates a pending request, including when the user comes back.

## Batch G.6

Both readers reproduced empty-token and mixed-burst differences on `33cde31`. The behavior reader also found decimal strings that Rust accepts. The lifetime reader found that an oversized composed title could suppress all later drawings. Both tested the other's findings and the coordinator reproduced all four. One repair round produced `aa149c5`.

- **Order and input.** A pending report for one token must wait behind another token's begin in the same read batch. Preserve separate deliveries, accept empty string tokens and normalize bounded decimal input before parsing. See [the review](../../phase95g6/review.md).
- **Display lifetime.** The guest script retains its items before submitting a drawing. Rejecting an oversized composition left the same invalid title in every future redraw. The worker now shortens rows on grapheme boundaries before enforcing the wire limits. K1 still rejects invalid or oversized frames.
- **Inherited disconnect behavior.** If a language server vanishes without ending a task, both editors can leave a spinner active. Unloading the plugin or exiting releases its timers. A dead plugin worker clears the drawing automatically.

## Batch G.5

Both readers confirmed the [draft findings](../../phase95g5/review.md) on debug and release. The coordinator reproduced them in real terminals. One repair round produced `1de84b3`.

- **Viewport ownership.** Reload and Save As can retire a drawing at unchanged coordinates. Refresh the drawing owner when the normal event misses it. An old reply must fail the view check even if the user switches away and back.
- **Jump placement.** The inherited `50j` then `130l` difference now matches the original. Plain and counted `G` and `gg` use the shared jump path. Wrapped end-of-file movement fills the screen from the bottom.
- **Theme preview.** A modal command owns the callback queue until dismissal. Mapping the two guide colors during paint keeps the preview visible without reentering the guest. Event ordering is covered separately from callback timing.
- **Known differences.** On the extra [wrapped 16G case](../../reports/phase-9.5-g-5/wrapped-center.json), K1 draws 22 guides and Rust draws 12 until the next vertical motion. Reloading after movement still resets the K1 cursor. The [event evidence](../../reports/phase-9.5-g-5/events.json) records duplicate buffer notifications, resize geometry and persistence differences.

## Batch G.4

Two independent readers challenged `2302b4c` and cross-checked the material cases in both profiles. One repair round produced `48b57e8`. The [integration tests](../../phase95g4/live_x.py) include delayed, malformed, unauthorized and interrupted shutdown paths. The [extra comparisons](../../phase95g4/regressions_x.py) exercise buffer metadata and the view visible after restart.

- **Serial cleanup.** A stalled capture and 15 peers that slept on exit took 5.3 to 5.5 seconds. Each process had its own grace period after the capture deadline. The editor now passes one absolute deadline to all active, staged and newly started plugin workers. The same probe took about three seconds after the repair and preserved the old bytes.
- **Interrupted capture.** SIGTERM after returning the terminal killed the editor while a test worker remained alive. The adapter now restores terminal settings first and keeps signal handlers through child cleanup. The probe requires an unchanged state file and no surviving worker marker.
- **Canceled startup.** Immediately quitting an unopened session with both grants could replace it with an empty session. Typing `:q` advances the input epoch without editing the scratch. Startup still checks that epoch. Shutdown checks whether the placeholder was actually edited and preserves the earlier list if the restore never took effect.
- **Unrelated owner data.** Both the original and K1 converted integers outside the signed and unsigned 64-bit ranges to floating point. A session commit now rejects an unsafe integer literal instead of rewriting unrelated data. Tests include both exact limits and quoted digits.
- **Inherited motion differences.** On very long wrapped lines, a counted jump can place the same cursor at a different screen row in the two editors. Both the pre-quit view and the post-restart view agree within each editor. The [viewport record](../../reports/phase-9.5-g-4/viewports.json) preserves the difference. Repeating individual motions matched. Plain Vim `G` was also unsupported in the previous keyboard subset. Neither difference was introduced by session saving. Revisit both with viewport and motion coverage.
- **Fixture corrections.** A rejected quit can be followed by a valid forced quit. The latter must still commit a filtered session. In tmux the dead-pane footer can push the diagnostic into scrollback, so the exit check includes it. The earlier exploratory Save As probe used an incomplete active-file list. The final test opens and checks the actual saved path.

## Batch G.3

The two reviewers challenged `91865dd` and repeated the material cases on both native profiles. [The repair](../../phase95g3/review.md) at `0d3381f` preserves the original startup comparisons.

- **Renamed private data.** An authorized snapshot named a file that did not yet exist. While a test launcher paused, the fixture moved the private state file there. The original name no longer identified the protected file. K1 displayed a test value belonging to another owner. Renaming the settings file or installing a replacement reproduced the problem. Record both identities directly from the descriptors that supply startup bytes, then compare those identities and the current protected targets against each actual open file. [The tests](../../phase95g3/live_r.py) include five rename, replacement and settings-link cases.
- **Process lifetime.** A simulated worker exited after a storage read. Its descendant returned a restore request followed by a partial frame. The draft rejected the request, but a marker proved the descendant survived shutdown. Supervise the private process group from the start of the ready call. Stop it before the leader can be reaped and its process ID reused.
- **Restored views.** Red preserves a saved wrap flag and defaults to wrapping when it is absent. The first draft used the startup config instead. Preserve the window override across buffer switches. Reset horizontal offsets on selection, even for a one-file cycle. Clamp oversized coordinates and apply the original row's column bounds before lifting the cursor to the saved top row.
- **Fallback.** If a saved window target is skipped, prefer a surviving saved current buffer. Otherwise use the first clean buffer. The [extra comparisons](../../phase95g3/regressions_r.py) cover missing or dirty targets, sparse indices, duplicate paths, long lines and near-end viewports.
- **Fixture corrections.** Early configuration tests caught newly synthesized defaults on older load messages. The worker now adds only the fields K1 supplied. The delayed paste check initially used Normal mode. It now explicitly enters Insert and checks the visible pasted text and unchanged disk bytes. The latency runner needed the session fixture directory on the import path. The [reproduction command](../README.md#phase-95g3-checks) includes it.

## Batch G.2

Both readers independently checked `0121721` against native debug and optimized Rust Red, then challenged each other's findings. The coordinator reproduced additional timing and count cases. One repair round led to `1681eab`. The [additional journey suite](../../phase95g2/regressions_s.py) and [event traces](../../phase95g2/events_s.py) retain the reproductions.

- **Numeric prefixes.** The draft treated a count as a pending operator. On `2/a`, the final key could start an insert. Allow a count before a search while preserving incomplete operators. Repeat `n` and `N` with their search causes. Recompute the keyword on counted `*` because matching `a` inside `ab` changes the next term. The bounded event expansion limit remains explicit.
- **Draft caret.** Left then a typed character appended to the query. Track the caret by UTF-8 byte offset, move by grapheme and copy the trailing bytes before growing the list. Recompute the preview from the original view.
- **Reload.** After an unsaved edit, `:e!` reset the cursor and changed the next match. Preserve a clamped view for an active search and discard old cached byte ranges even if the revision number is reused.
- **Cancellation race.** A rapid ordinary motion, slash and Escape could retire a pending clear after the plugin had already reset its local state. Hold the clear for the committed search until the user cancels or submits the draft. A new term supersedes that clear.
- **Rapid Insert.** Red keeps the entry column when the plugin interrupts an empty Insert. The draft sometimes processed Escape first. Allow the queued listener a short delivery window with an absolute deadline. A delayed callback cannot change the cursor of a later edit.
- **Repeated clear.** The second independent Lua clear failed to emit its event. Keep the reentrancy guard for listeners and treat a new command as a separate request. Explicit clears now agree with Red.
- **Costly expressions.** On this machine a repeated scan for `a+b|a` took about 24 ms on 12,000 copies of `a` and 97 ms on 24,000. The bridge now checks a soft limit between groups of matches. The [budget test](../../phase95g2/live_s.py) checks rejection, unchanged position and a successful next search.
- **Earlier checks.** The original keyboard comparison driver needed an exhaustive value for Search. The adapter-only commit `17c6234` keeps existing tag values. The older keyboard workload never enters a workspace prompt. Its frozen expectations remain in force.

## Batch G.1

Two readers independently probed `709c4dc` and cross-checked each other's cases. Both used the original and candidate debug and optimized terminals. The coordinator reproduced the request limit failure separately. The first repair round produced `365b706`.

- **Input reaching the wrong owner.** `F4 x` deleted the first document character in K1. `F4 i x` inserted text. Both sequences stayed in Red's picker. Keep the originating dialog alive during callbacks. Replay pending events only on a confirmed continuation. A different prompt drops the old input. Added [real terminal comparisons](../../phase95g/regressions_g.py) and [paste and confirmation checks](../../phase95g/live_g.py).
- **Empty queries and selections.** After Down, Backspace and Enter with an empty query, Rust opened the first file and K1 opened the second. Refilter on Backspace even when the field is empty. Red also toggled previews for `z F4 Backspace` with zero matching rows. The callback now receives a null item. Rechecked earlier dialog behavior.
- **Action declarations.** The draft rejected an action as the sole callback and an explicitly empty actions list. It accepted an object in place of a sequence. Check the decoded Lua array representation and accept any supported handler independently.
- **Changed callback data.** Mutating a nested field of the action event changed the item delivered on Enter in K1. The pinned picker clones the row. Copy the payload before invoking the action handler.
- **Expired handles.** A 31st preview toggle hit the 32-request limit and later calls failed during cleanup. Keep the limit. Closing a retired handle now leaves any new picker alone. The [framed test](../../phase95g/channel_g.py) checks recovery on the same worker.
- **Test isolation.** A disposable diagnostic initially shared Cargo's target with the real worker. The normal test invocation picked up the diagnostic entry. Isolated the diagnostic target and rebuilt both standard workers. Supplying a long precomputed request stream through a pipe also filled both directions on macOS. The stress test now supplies input from a temporary file while draining output. No production transport change was needed.

## Batch F

Two independent readers challenged `41e9b5c` using disposable local workspaces. They repeated the cursor, paging and provider lifetime findings across profiles. The [regression suite](../../phase95f/regressions_f.py) and [terminal probes](../../phase95f/live_f.py) preserve the controls and reproductions.

- **Provider loss.** A provider exited after requesting a save and left a child holding its socket. The draft kept the prompt open. The adapter now checks the group leader while polling and before a decision. The new test requires dismissal, child cleanup and unchanged disk bytes.
- **Path policy.** The initial matcher missed a root-level document for `**/*.md` and `**/doc.md`. The pinned editor denied both. A leading globstar may match zero directories. The file policy also checks the original prohibition on writing `red.toml` without regard to case. Permission is rechecked when the user answers.
- **Cursor and viewport.** Red's existing test inserts two lines above line 25 and edits line 30. The draft kept the cursor on the old row. The new path maps the original text from zero-based 25:8 to 27:8. It restores the viewport and cursor on undo and redo. Large diffs have a bounded fallback.
- **Read pages.** The draft used the LSP integer bounds for line numbers. Red accepts larger unsigned start lines and returns an empty page past the end. The fix caps the index before converting to platform size.
- **Turn ownership.** An unchanged approved save cleared the preceding read, and even cancelling a colon prompt permanently invalidated it. File binding now survives unrelated finished commands. A switch, reload, changed revision or a declined decision still invalidates authority.
- **Comparison fixtures.** The first file-policy probe exposed incompatible no-follow flags on macOS. The native adapter now selects the same flag as the checked writer. The history probe initially requested only a document grant, while history requires workspace access. A first sequence comparator compared earlier writes to the final revision and treated an error as revision zero. The corrected observer checks each step and preserves the last reported token on failure. The original frozen outcomes stayed fixed.

The ownership reader's final follow-up ended before the additional multi-call cross-check. The coordinator repeated that check directly against both native Red and K1 profiles. This is reduced independent coverage for that one follow-up.

## Batch E

Two independent readers challenged `2b395d1` and repeated each other's reproductions with debug and optimized builds. [Service comparisons](../../phase95e/regressions_e.py), [native tests](../../phase95e/port_test.c) and [interactive probes](../../phase95e/live_e.py) preserve the cases.

- **Process group lifetime.** A provider left a same-group child that closed both output streams and wrote a marker after the editor had quit. Poll for leader exit with `waitid` and `WNOWAIT`, then stop the remaining group before reaping. The new check verifies that the recorded child goes away and the marker never appears.
- **Output accounting.** A 3 MiB line previously charged one line overflow, then delivered a later line and a successful exit. The transport now counts raw bytes across both streams, including discarded data. A smaller overflow still recovers the next line. At the total cap it reports an error and stops the job.
- **Directory failures.** A granted directory request for a regular file or missing path returned a permission denial. Rust's scanner and supplied fixture replies preserve distinct errors in a table. The corrected path keeps refused paths and private state separate from these ordinary failures.
- **Lua return counts.** The behavior reader observed an extra nil after successful directory and search results, plus one result from the stream stop helper. The coordinator reproduced the same extra value for configuration and storage reads and storage writes. Corrected the common request wrapper, retained numeric callback IDs and checked success counts and error pairs. The original worker also accepts decimal delay strings, nonnegative fractions and integer debounce keys.
- **Cancellation timing.** One reader saw a missed Escape notice in a release probe that waited a fixed 25 ms. The editor now signals a pending search after accepting the request. The probe waits for that state before pressing Escape and verifies the next query succeeds.

An expanded native output test initially hit its polling limit. A 2 MiB transfer through an anonymous pipe took 4,130 polls in a direct diagnostic. Reusing the framed transport's local socket setup reduced the same diagnostic to 150 polls. Both transports keep the producer blocking and the reader nonblocking. The existing language-service tests exercise the shared setup. An extra Unicode argument test originally used a JSON escape that Lua cannot parse. The corrected test passes the literal UTF-8 argument. Frozen reference inputs and expected values stayed unchanged.

**Inherited picker fixture.** The Phase D retype journey used `z` for an empty match. A sanitizer run opened first.rs instead of snow.lua. Both the previous and current binaries reproduced it when the temporary directory contained `z`. K1 displays absolute file names, so the directory provided a real match. A path without `z` kept the picker open for Backspace and retyping, as in the Rust fixture's relative file names. [The runner](../../phase95d/verify_d.py) now gives JumpBuffer a private, hexadecimal directory under /private/tmp. The same keys and original expectation passed six repetitions per build. [A separate case](../../phase95d/regressions_d.py) deliberately matches a parent directory in both implementations. The comparison retained the original service baseline and renewed the held-out set after this test-only change.

## Batch D

Two readers challenged `d4775f3` independently using the Rust CLI and the native terminal. Each then ran the other's reproductions in isolated scratch directories. The [47 regression journeys](../../phase95d/regressions_d.py) include the findings and control cases.

- **Dialog replacement and ordering.** The ownership reader opened First and then Second. Rust showed Second alone. The draft showed both and invoked both callbacks. Opening a callback dialog followed by a blocking input also resurrected First. An outstanding configuration read must run before submission in either registration order. A read callback may itself replace the pending dialog. Both profiles reproduced the difference. The worker now owns a single pending continuation and drains ready callbacks before dispatch.
- **Cancellation.** Both readers observed a difference using Lua's `select("#", ...)`. Input cancellation produces zero results and picker cancellation produces two. Treating both as one nil lost observable information.
- **Selection and filtering.** The behavior reader typed uppercase A on two rows named apple and Apple. Rust chose Apple and the draft chose apple. The fix respects uppercase ASCII, explicit empty IDs and path metadata. Filtering by a parent directory now works when `data.search_path` or a FilePath ID supplies the path. The renderer preserves a separate annotation and detail.
- **Composer.** A tab was dropped, moving up from the end of a second line stayed on that line, and Escape then `i` inserted at the wrong position. The coordinator repeated all three against the original. Painting and movement now share wrapped lines, and Normal mode positions the caret on a grapheme.

The first terminal comparator sampled a partially painted title and the old status before an asynchronous buffer switch completed. The dialog now shows the regular running notice while the worker resumes. The comparator waits for complete rows and checks the status after a snapshot. An early clipping test expected the single ellipsis glyph while the editor displayed three periods. The terminal check now asserts the actual visible clipping marker. Neither change touched the frozen Rust results.

After the cancellation fix, the dirty-buffer test called `tostring(ctx.ui.input(...))` and failed. Both Rust profiles raised the same Lua error because `tostring` requires one argument and received none. Assigning the return to a variable first converts the absent value to nil. The corrected probe exercises both outcomes and checks that Escape, an error and a reload all preserve the original editing session.

## Batch C

Two independent readers challenged `0685ddc` and repeated the findings across both profiles. The [review comparisons](../../phase95c/regressions_c.py) cover the Rust CLI observations. The [terminal checks](../../phase95c/live_c.py) cover discovery, failed replacements, isolation and shutdown separately.

- **Configuration and storage.** A local snapshot bypassed the queue and returned a table where callback users expect a numeric request ID. A blocking read now resumes behind earlier callbacks. Configuration declarations run before reads requested by activation. Blocking reads in initialization and activation fail. Empty keys differ from absent keys. A write of Lua nil needs an explicit JSON null sentinel, otherwise Lua removes the field and leaves the old value on disk.
- **Trigger delivery.** A manifest trigger needs a subscription even without an explicit listener. Both `editor:ready` and `onEvent:editor:ready` can wake a discovered package. Unknown activation metadata can coexist with direct loading. It does not enable unsupported host events.
- **Rollback.** Old export hooks could mutate their own variables when a replacement failed to parse. A counter now stays at zero after syntax, unresolved import and invalid activation-command failures. The next valid replacement imports one. A failed import leaves the previous registration active.
- **Cancellation and reload.** A further control on `3e74001` returned only the second independently registered callback. Red runs both. Two suspended continuations with the same task key instead resume only the newest one. Explicit reload of a pending package activates it even before a trigger arrives. No earlier state exists in that case.
- **Legacy worker shutdown.** The Phase 9 save-order check observed a correct file save followed by an unsolicited exit request, reproduced in debug and release. Workers now opt into that final request through their catalog. The original test still checks the exact single save. A separate probe requires the save followed by exit and verifies saved bytes.

The first baseline attempt used a local Lua function name that shadowed a probe variable. Its string conversion included an address. That cohort was discarded before any candidate scoring. The corrected helper and a fresh cohort produced repeatable traces. A direct invocation of the new review script initially lacked its sibling import directory. The script now sets it explicitly like the other launchers.

## Batch B

Two readers independently reviewed `b5640de` and then ran each other's reproductions. Both profiles agreed on the following differences. See [the additional 28 journeys](../../phase95b/regressions_b.py).

- **Callback scheduling and arguments.** The ownership reader showed that deferring all callbacks until the handler returned could edit the wrong file. Red captures a blocking query's answer, runs previously queued callbacks and then resumes the caller. A nested blocking query queues the suspended callback in the same order. A callback receives its raw payload and numeric request ID, including when the lookup fails. The optional worker now uses a private coroutine queue. The test checks the text in both open buffers and the selected file after the callback.
- **Cursor origin and scrolling.** The behavior reader found that `vx` followed the caret instead of the content origin. Setting the cursor also applied normal scroll margins in cases where Red scrolls minimally or centers a jump. The fix uses the pane gutter and explicit positioning rules. The agreed out-of-range line clamp remains in place even where the original fixture can expose a trailing empty line.
- **Text width and row endings.** A ligature spanning two graphemes can occupy one cell. The temporary Unicode bridge now measures the whole string with the pinned width library and applies Red's separate rule for controls. Viewport text preserves Unicode line separators and trims only CR and LF.

Both readers checked the other set of findings. The suspected discrepancy in a long event message came from terminal clipping. The event comparison uses short summaries from the actual Lua listeners. Branch ancestry, history ownership and the inactive-buffer controls matched. No change was made to any frozen expected result.

Apple Clang 21 rejected the single-pointer lifetime markers emitted by K1's LLVM. For independent ASan assembly the helper supplies the legacy unknown-size operand and preserves the pointer and lifetime markers. An earlier-suite run detected source drift during the repairs. Its partial results were discarded.

## Batch A

Two readers independently checked `9ecc68e` and then reproduced each other's cases against both Rust and K1 profiles. They confirmed two differences. Neither finding was refuted. Use [the review suite](../../phase95/regressions.py) to replay the 29 cases, including control inputs.

- **CRLF joins in an edit batch.** Both readers found that inserting LF after CR can change the position of a later replacement in the same transaction. One demonstrated that a replacement previously identical to its source can become a change. The other showed the inverse and the revision impact of merging adjacent insertions. Validate ranges and expected text against the original, then account for newly joined terminators while preparing the reverse application order. Determine unchanged edits and intermediate size limits at that point. Compare revision counts after both apply and undo.
- **Equivalent active paths.** The behavior reader demonstrated that Red accepts `t/../doc.md` even when directory `t` is missing. The ownership reader confirmed it for undo too. Compare document names lexically against the active path. The save path and its symlink restrictions remain separate.

The coordinator also measured a 512-byte transfer per nonblocking poll on the test Mac. A 512 KiB snapshot timed out. Local Unix streams with bounded buffers moved the full fixture in about 27 ms in the diagnostic run. The regular timeout stayed at three seconds. The [boundary check](../../phase95/live.py) verifies that an oversized edit fails without modifying the original. Earlier formatter and language server checks exercise the same transport.

The Phase 5 check correctly rejected the new history implementation under its original hash. [The versioned mapping](../../phase95/history.json) names both hashes. Only the implementation digest for transaction metadata changes. Keep the original corpora, field comparisons and the other lower-layer dependencies immutable.

The current worker rejects some malformed options as handled errors where Rust may ignore an extra field or abort the command. Exact malformed-input behavior, nonactive paths and other guest entry points remain Phase 9.5 compatibility work.
