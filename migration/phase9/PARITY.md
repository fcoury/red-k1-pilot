# Parity

Use [the agreement](../../phase9/contract.md), [inputs](../../phase9/cases.py), [normalization](../../phase9/harness.py) and [ABI](../../phase9/abi.md). Build with `env -u NO_COLOR python3 -B phase9/build.py`. The coordinator runs `phase9/freeze.py` once per new cohort. Keep the comparison executable separate from both the editor and VM adapter. Test the same behavior through real terminal output. The pilot excludes nondeterministic stack frames, path prefixes and host timing from equality.
