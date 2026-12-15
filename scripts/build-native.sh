#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
build_dir="$root/.native-build"
upstream="https://github.com/topoteretes/cognee-rs.git"
revision="c0a99a1f5de10c24121d961db74ad6e008bb3908"
toolchain="1.100.1"
features="cognee-cli/postgres,cognee-cli/pggraph,cognee-cli/pgvector,cognee-cli/tiktoken"

mkdir -p "$build_dir" "$root/native/bin"
source_dir="$(mktemp -d "$build_dir/source.XXXXXX")"
trap 'rm -rf -- "$source_dir"' EXIT

git -C "$source_dir" init -q
git -C "$source_dir" fetch -q --depth 1 "$upstream" "$revision"
git -C "$source_dir" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD
test "$(git -C "$source_dir" rev-parse HEAD)" = "$revision"
git -C "$source_dir" apply "$root/native/cognee.patch"
cp "$root/native/Cargo.lock" "$source_dir/Cargo.lock"

export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$build_dir/target}"
target="$(rustc "+$toolchain" -vV | awk '/^host:/ { print $2 }')"
test -n "$target"
manifest="$source_dir/Cargo.toml"
cargo "+$toolchain" build --locked --manifest-path "$manifest" -p cognee-cli \
  --no-default-features --features "$features" --target "$target" --bin decision-ledger-bridge
cargo "+$toolchain" tree --locked --manifest-path "$manifest" -p cognee-cli \
  --no-default-features --features "$features" --target "$target" \
  -e normal,build --prefix none --format '{p}' > "$build_dir/cargo-tree.txt"
python3 "$root/scripts/native-sbom.py" "$source_dir" "$build_dir/cargo-tree.txt" "$build_dir/native.cdx.json"
install -m 0755 "$CARGO_TARGET_DIR/$target/debug/decision-ledger-bridge" "$root/native/bin/decision-ledger-bridge"
printf 'Built %s\nSBOM %s\n' "$root/native/bin/decision-ledger-bridge" "$build_dir/native.cdx.json"
