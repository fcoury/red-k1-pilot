# Findings

Two independent readers reviewed `4d033f3`. They ran disposable scripts in both profiles, then reproduced each other's observations. [The additional journeys](../../phase9/regressions.py) preserve the inputs and the comparisons. All differences below were confirmed in the draft. No finding was refuted.

| Input | Observed difference | Correction |
| --- | --- | --- |
| Explicit grant plus a non-Boolean declaration | Lua truthiness allowed a tool Red rejected. Both readers found this independently. | Test for literal Boolean true at registration and on a fresh invocation. |
| Unicode and dotted command names | The worker applied an ASCII restriction meant for owner IDs. | Respect the command length and whitespace rules. Reject control characters. |
| No arguments and legacy raw arguments | A callback received an empty table in place of an absent argument. Raw invocation fields were missing. | Preserve callback arity and the invocation fields. Keep named argument checks separate. |
| Wrong result or returned error | Normal commands lost the warning or type failure after a printed message. An agent error could become a successful null result. | Validate ordinary returns and preserve emitted messages. Fail a tool returning an error table. |
| Mixed tables and arrays with nulls | Automatic conversion dropped non-array keys and rejected an explicit JSON null. | Bound and check every table key and value before returning data. |
| Multiple errors while delivering one event | Both engines reduced repeated failures to one flag. A later message could appear ahead of a failure. | Record a marker at each failure. K1 validates the marker and supplies the owner. |

The behavior reader first identified the table and nested null cases, the agent error return and the Husk failure example. The ownership reader demonstrated multiple Lua failures, the order of failures across owners and returned listener errors. Both checked command returns. Failed cross-owner replacement, registration order on reload and ordinary numeric outcomes matched. Duplicate commands within one file fail activation in both implementations. The pilot presents a generic load failure for a malformed file and a conflict notice for an existing owner of a command.

The Rust observer returns separate lists of failed owners and actions. The original cases have unambiguous order. The additional middle and last failure tests check both lists and use the known declaration order to reconstruct interleaving. The frozen comparator alone cannot establish arbitrary interleaving. See [the supplement](PARITY.md).

The coordinator and translator also found that dropping a delayed reply could erase the unload notice. The host drops the stale callback without replacing the notice. A full notification queue can no longer turn a committed write into a failed save. These fixes preceded the review.
