# Exit protocol review

The [initial boundary](abi.md) remains in force. Independent probes on the draft showed that closing the terminal and finishing worker cleanup need separate lifetimes. Restore the screen and terminal settings first, keep signal handlers until the worker groups are retired, and bound stage cancellation, callback delivery, capture and final child cleanup with the same monotonic deadline. Keep the original no-grant exit path. Interrupting a pending capture fails it. A pre-quit interruption does not trigger a save.

Typing a quit command changes the input epoch. That protects the startup scratch from a delayed restore. Use the actual document and history state at exit to distinguish an unedited placeholder from intentional edits. With both grants, retain an earlier nonempty or unusable session if startup could not replace that placeholder.

Red and K1 both round integer literals outside the signed and unsigned 64-bit domains when normalizing JSON. A capture must not silently rewrite an unrelated owner's value. Check the existing state before committing, reject unsupported integer literals and keep the original bytes. The grant applies only to the host-managed workspace entry. Direct guest access to that namespace is denied.

[Additional terminal comparisons](regressions_x.py) cover ordinary long-distance navigation, named files, Unicode, dirty selections, saving, and wrapped rows. A large counted jump in a long wrapped file can yield different scroll positions before quit. Record each editor's actual pre-quit and reopened screen separately for that case. Keep this inherited motion difference visible. The baseline and scored expectations are unchanged.
