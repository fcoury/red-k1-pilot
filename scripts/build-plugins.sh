#!/bin/sh
# Optional local Lua and Husk runtime. Never download or modify the Red tree.
set -eu
unset NO_COLOR
cd "$(dirname "$0")/.."
pin=705bf1bd203f49d99aeedd9468bad19a1ffa54bd
if ! test -d reference/crates/husk || test "$(git -C reference rev-parse HEAD)" != "$pin" ||
   test -n "$(git -C reference status --porcelain -- crates Cargo.toml Cargo.lock)"; then
    printf '%s\n' "Building the optional worker requires a clean Red reference at $pin." >&2
    exit 1
fi
export CARGO_TARGET_DIR="$PWD/.work/phase9/target"
cargo build --release --locked --manifest-path native/plugins/Cargo.toml
mkdir -p bin
cp "$CARGO_TARGET_DIR/release/red-k1-plugins" bin/red-k1-plugins.new
mv -f bin/red-k1-plugins.new bin/red-k1-plugins
printf 'Built %s/bin/red-k1-plugins\n' "$PWD"
