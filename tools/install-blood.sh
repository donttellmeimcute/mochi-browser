#!/usr/bin/env bash
# Install only inside a user-selected or local cache. Print the bin directory.
set -euo pipefail
version=0.0.28
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) target=macos-arm64; sha=67037f4b13d6e8eacfd9f320dac2a02f9f6fe393263bed06d02ba281db2d9ee1 ;;
  Linux-x86_64) target=linux-x86_64; sha=6722f48ec0407017595c0539682077132385607710f1657e3766884a6483365b ;;
  Linux-aarch64) target=linux-arm64; sha=657610f36a2c0b04148a651f2f1308f58ef304e11f2991a4b7e0ad2207db1bce ;;
  *) echo "Se necesita macOS arm64 o Linux x86_64/aarch64." >&2; exit 2 ;;
esac
base="${MOCHI_TOOL_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/mochi}"
folder="$base/blood-$version-$target"
mkdir -p "$folder"
if [[ ! -x "$folder/bin/blood" ]]; then
  artifact="blood-$version-$target.tar.gz"
  curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --retry 3 \
    "https://github.com/anomalyco/blood/releases/download/v$version/$artifact" -o "$folder/$artifact"
  (cd "$folder" && echo "$sha  $artifact" | shasum -a 256 -c - >&2)
  tar -xzf "$folder/$artifact" -C "$folder"
fi
compiler=$(find "$folder" -type f -path '*/bin/blood' -print -quit)
test -n "$compiler"
"$compiler" --version >&2
dirname "$compiler"
