#!/usr/bin/env bash
# Run the app itself against an isolated HTTP origin. Only Debug accepts --local-test.
set -euo pipefail
cd "$(dirname "$0")/../.."
variant="${1:?mac o simulator}"
products="$PWD/build/AppleQA/Build/Products"
out="$PWD/build/captures/$variant"
mkdir -p "$out"
xcode=(xcodebuild -quiet -project "${MOCHI_TEST_PROJECT:-platforms/apple/Mochi.xcodeproj}" -derivedDataPath "$PWD/build/AppleQA" -configuration Debug CODE_SIGNING_ALLOWED=NO)
python3 tests/portable/fixture.py &
server=$!
cleanup() {
    kill "$server" 2>/dev/null || true
    if [[ -n "${mochi_pid:-}" ]]; then kill "$mochi_pid" 2>/dev/null || true; fi
    if [[ -n "${uuid:-}" ]]; then xcrun simctl shutdown "$uuid" || true; fi
}
trap cleanup EXIT
if [[ "$variant" == mac ]]; then
    arch="$(uname -m)"
    "${xcode[@]}" -scheme MochiMac -destination "platform=macOS,arch=$arch" "ARCHS=$arch" ENABLE_DEBUG_DYLIB=NO build
    app="$products/Debug/Mochi.app"
    # Xcode can leave unsigned preview/debug libraries on Intel. Sign nested
    # code first, even if a future SDK ignores ENABLE_DEBUG_DYLIB.
    for binary in "$app"/Contents/Frameworks/*.dylib "$app"/Contents/MacOS/*.dylib; do
        if [[ -f "$binary" ]]; then codesign --force --sign - "$binary"; fi
    done
    codesign --force --sign - "$app"
    codesign --verify --deep --strict "$app"
    export MOCHI_QA_PATH="$out"
    sourceDir="$out"
    "$app/Contents/MacOS/Mochi" --local-test &
    mochi_pid=$!
elif [[ "$variant" == simulator ]]; then
    "${xcode[@]}" -scheme MochiPhone -destination 'generic/platform=iOS Simulator' ARCHS=arm64 ENABLE_DEBUG_DYLIB=NO build
    app="$products/Debug-iphonesimulator/Mochi.app"
    codesign --force --sign - "$app"
    bundle=io.github.donttellmeimcute.MochiPhone
    uuid="$(xcrun simctl list devices available -j | python3 -c '
import json, os, sys
ios = [(tuple(map(int,key.split("iOS-")[-1].split("-"))),item) for key, devices in
       json.load(sys.stdin)["devices"].items() if "iOS-" in key for item in devices
       if item["name"].startswith("iPhone") and item["isAvailable"]]
# Prefer a standard screen when possible. Xcode may include a newer, incompatible runtime.
version = int(os.environ.get("MOCHI_IOS_MAJOR",18))
if "MOCHI_IOS_MAJOR" in os.environ:
    ios = [pair for pair in ios if pair[0][0]==version]
runtime, device = max(ios, key=lambda pair:(pair[0][0]==version,pair[0],pair[1]["name"].endswith(" Pro")))
print("Simulator",device["name"],"iOS",".".join(str(i) for i in runtime),file=sys.stderr)
print(device["udid"])')"
    # First boot can spend several minutes migrating simulator data.
    # This is separate from the app launch metric or the UI time limits.
    python3 -c 'import subprocess,sys; subprocess.run(["xcrun","simctl","bootstatus",sys.argv[1],"-b"],check=True,timeout=900)' "$uuid"
    xcrun simctl install "$uuid" "$app"
    xcrun simctl launch "$uuid" "$bundle" --local-test
    sourceDir="$(xcrun simctl get_app_container "$uuid" "$bundle" data)/Documents/MochiQA"
else
    exit 2
fi
limit="${MOCHI_TEST_LIMIT:-115}"
[[ "$limit" =~ ^[1-9][0-9]{0,3}$ ]] && ((limit <= 2100)) || exit 2
for ((i=0; i<limit; i++)); do
    if [[ -s "$sourceDir/result.txt" ]]; then break; fi
    if [[ "$variant" == mac ]]; then kill -0 "$mochi_pid" || break; fi
    sleep 1
done
if [[ "$variant" == simulator && -d "$sourceDir" ]]; then
    ditto "$sourceDir" "$out"
fi
if [[ ! -s "$out/result.txt" ]]; then
    echo "::error::El cliente de prueba no generó el resultado"
    if [[ "$variant" == simulator ]]; then
        xcrun simctl io "$uuid" screenshot "$out/timeout.png" || true
    fi
    for report in "$HOME"/Library/Logs/DiagnosticReports/Mochi*.ips; do
        if [[ -f "$report" ]]; then head -c 5200 "$report"; fi
    done
    exit 1
fi
cat "$out/result.txt"
grep -q '^PASS' "$out/result.txt"
