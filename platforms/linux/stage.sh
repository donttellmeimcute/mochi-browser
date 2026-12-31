#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
case "$(uname -m)" in
    x86_64) arch=x64 ;;
    aarch64) arch=arm64 ;;
    *) echo "Usa x86_64 o aarch64" >&2; exit 2 ;;
esac
bash tools/native.sh "linux-$arch"
out="$PWD/build/mochi-linux"
mkdir -p "$out"
cp "build/native/linux-$arch/libmochi_core.so" "$out"
cp platforms/linux/*.py "$out"
python3 tools/portable_assets.py webkit "$out/resources"
