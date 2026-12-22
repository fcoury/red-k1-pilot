#!/bin/sh
# Build the native editor without the Rust Red checkout or the pilot harness.
set -eu
unset NO_COLOR
cd "$(dirname "$0")/.."

case "${1-}" in
  ""|--release) k1_mode=--optimize ;;
  --debug) k1_mode=--debug ;;
  *) echo "usage: scripts/build.sh [--release | --debug]" >&2; exit 2 ;;
esac

# The temporary text bridge links the pinned Unicode and regex libraries.
export CARGO_TARGET_DIR="$PWD/.work/phase7/unicode"
cargo build --release --locked --manifest-path native/Cargo.toml
mkdir -p src/text/libs bin
cp "$CARGO_TARGET_DIR/release/libredunicode.a" src/text/libs/libredunicode.a.new
mv -f src/text/libs/libredunicode.a.new src/text/libs/libredunicode.a
k1 build src "$k1_mode" --no-cache

# Publish by rename, preserving the inode of any already running build.
cp src/.k1-out/src bin/red-k1.new
mv -f bin/red-k1.new bin/red-k1
printf 'Built %s/bin/red-k1\n' "$PWD"
