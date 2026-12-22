# Restore implementation notes

The [initial boundary](abi.md) described the four arguments needed for a direct-child read. Integration added two trusted path arguments to protect the settings file even when a symlink points to it. The final signature is `red_restore_read(root, leaf, config_path, state_path, output, capacity)`. Only the editor supplies the trusted paths. The native adapter checks the directory against the process working directory, opens a direct child without following links and compares its descriptor identity against the approved entry and protected files. The original Phase F file policy and ignore rules remain in use.

A restore also checks `red_child_current`. It requires an empty send queue and a quiet response channel, and checks the original process using a nonblocking wait without consuming the exit status. A descendant retaining a departed worker's socket cannot complete a restore.

The worker runs ready listeners as separate bounded tasks. It checks the snapshot submitted to Lua against the value returned from that invocation's storage read. Only the saved entry key crosses back to K1. The editor loads its own copy, checks the generation, grant, input, deadline and scratch state and builds a replacement before changing the workspace. The working directory is exposed only during the matching ready callback.
