#!/usr/bin/env bash
# Verify the exact download, including relative paths and whitespace in the parent directory.
set -euo pipefail
cd "$(dirname "$0")/../.."
root="$(mktemp -d "$PWD/build/relocated.XXXXXXXX")"
project="$root/Mochi para Mac e iPhone"
mkdir -p "$project"
ditto -x -k dist/Mochi-0.2.0-Xcode.zip "$project"
if grep -E '/Users/|/Volumes/' "$project/Mochi.xcodeproj/project.pbxproj"; then
    echo "::error::El proyecto contiene una ruta local"
    exit 1
fi
xcodebuild -quiet -project "$project/Mochi.xcodeproj" -scheme MochiPhone \
    -derivedDataPath "$root/Device" -destination 'generic/platform=iOS' \
    -configuration Release CODE_SIGNING_ALLOWED=NO ARCHS=arm64 build
test -s "$root/Device/Build/Products/Release-iphoneos/Mochi.app/MochiData/filters.json"
ditto -x -k dist/Mochi-0.2.0-macOS-universal.zip "$root/mac"
codesign --verify --deep --strict "$root/mac/Mochi.app"
ditto -x -k dist/Mochi-0.2.0-iPhone-simulator-arm64.zip "$root/sim"
codesign --verify --deep "$root/sim/Mochi.app"
echo "PASS: unpacked Xcode project for iPhone, macOS and simulator signatures"
if [[ -n "${GITHUB_ENV:-}" ]]; then
    echo "MOCHI_TEST_PROJECT=$project/Mochi.xcodeproj" >> "$GITHUB_ENV"
    mkdir -p build/captures/mac
    xcrun swiftc -O tests/portable/mac_startup.swift -o "$root/measure"
    "$root/measure" "$root/mac/Mochi.app/Contents/MacOS/Mochi" build/captures/mac/startup.json
fi
