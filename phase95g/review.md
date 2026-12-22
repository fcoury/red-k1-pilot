# Picker continuation · Protocol revision 2

The [original protocol](abi.md) and the frozen Phase G.1 fixtures at `f674475` still describe ordinary selection and cancellation. Two independent reviews of `709c4dc` established two changes for actions. Both ends of the local boundary must be updated together.

1. Red's [picker](../reference/src/ui/picker.rs#L1252) passes an optional selected item. An action with no matches returns `{"action":"toggle_preview","query":"z","index":null}` in the response value. A defined index is still one-based. Every event receives its own copy. An action may be the only callback. The actions field is a sequence even if it has no entries.
2. Input during a callback still belongs to the picker. A reissued `OpenPicker` for the same handle includes `continuation` with the original action call number. Recheck generation, command ID, previous call and binding. Permit intermediate host calls. A new modal starts with no prior input. A failed or retired picker releases its pending events. Closing it later cannot affect a newer handle.

[The native reproductions](regressions_g.py) exercise these cases in both original Red terminals and all candidate builds. [The worker test](channel_g.py) checks correlated action frames, the call limit and recovery. [The integration checks](live_g.py) cover replacement with a confirmation, fast keys and bracketed paste. Recheck the earlier dialog suite because Backspace on an empty query also resets the ordinary picker selection.
