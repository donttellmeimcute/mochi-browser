#!/usr/bin/env bash
# Produce the same FFI surface for every 64-bit host.
set -euo pipefail
cd "$(dirname "$0")/.."
target="${1:?Indica el destino de Blood}"
out="$PWD/build/native/$target"
mkdir -p "$out"
kind=cdylib
case "$target" in
  linux-arm64|linux-x64) name=libmochi_core.so ;;
  android-arm64)
    name=libmochi_core.so
    if [[ -z "${ANDROID_NDK_HOME:-}" && -n "${ANDROID_HOME:-}" ]]; then
      ANDROID_NDK_HOME="$(ls -d "$ANDROID_HOME"/ndk/* | sort -V | tail -1)"
    fi
    export ANDROID_NDK_HOME="${ANDROID_NDK_HOME:?Falta el NDK de Android}"
    case "$(uname -s)" in
      Linux) host=linux-x86_64 ;;
      Darwin) host=darwin-x86_64 ;;
      *) exit 2 ;;
    esac
    export BLOOD_CC="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/$host/bin/clang"
    test -x "$BLOOD_CC"
    ;;
  macos-arm64|macos-x64) name=libmochi_core.dylib ;;
  ios-arm64)
    kind=staticlib; name=libmochi_core.a
    export BLOOD_IOS_SDK="$(xcrun --sdk iphoneos --show-sdk-path)"
    ;;
  ios-sim-arm64)
    kind=staticlib; name=libmochi_core.a
    export BLOOD_IOS_SIMULATOR_SDK="$(xcrun --sdk iphonesimulator --show-sdk-path)"
    ;;
  *) echo "Destino sin configurar: $target" >&2; exit 2 ;;
esac
export BLOOD_CPU=generic
export BLOOD_JOBS="${BLOOD_JOBS:-3}"
blood build chromium_blood --emit "$kind" --release --target "$target" \
  --emit-header "$out/mochi_core.h" -o "$out/$name"
test -s "$out/$name"
grep -q mochi_dispatch "$out/mochi_core.h"
file "$out/$name"
