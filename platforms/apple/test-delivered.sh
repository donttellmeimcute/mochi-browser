#!/usr/bin/env bash
# Build the UI test runner from the Xcode project, then test the extracted
# simulator download in place of Xcode's freshly built app.
set -euo pipefail
cd "$(dirname "$0")/../.."
root="$PWD"
qa="$(mktemp -d "$PWD/build/Phone.XXXXXXXX")"
archives="$root/dist"
mkdir -p "$qa/src/UITests" "$root/build/iphone-qa"
ditto -x -k "$archives/Mochi-0.2.0-Xcode.zip" "$qa/src"
cp tests/portable/ReleaseTests.swift "$qa/src/UITests/"
python3 tests/portable/fixture.py &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
cd "$qa/src"
cat >> project.yml <<'YML'
  MochiCheck:
    type: bundle.ui-testing
    platform: iOS
    sources:
      - UITests
    dependencies:
      - target: MochiPhone
    settings:
      base:
        PRODUCT_NAME: MochiCheck
        PRODUCT_BUNDLE_IDENTIFIER: io.github.donttellmeimcute.MochiCheck
        TEST_TARGET_NAME: MochiPhone
        SWIFT_OBJC_BRIDGING_HEADER: ""
        TARGETED_DEVICE_FAMILY: "1"
        ARCHS: arm64
schemes:
  Integration:
    build:
      targets:
        MochiPhone: all
        MochiCheck: [test]
    test:
      config: Release
      targets:
        - MochiCheck
YML
curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 \
    https://github.com/yonaskolb/XcodeGen/releases/download/2.49.1/xcodegen.zip -o "$qa/xcodegen.zip"
echo "85a9fc411a8d0c1679093b9cd56f6cc4d6b360758eb8a0819cc730e10730f63b  $qa/xcodegen.zip" | shasum -a 256 -c -
unzip -q "$qa/xcodegen.zip" -d "$qa"
"$qa/xcodegen/bin/xcodegen" generate
phone="$(xcrun simctl list devices available -j | python3 -c '
import json, os, sys
major = int(os.environ.get("MOCHI_IOS_MAJOR", "18"))
devices = [(tuple(map(int, runtime.split("iOS-")[-1].split("-"))), device)
           for runtime, items in json.load(sys.stdin)["devices"].items()
           if f"iOS-{major}-" in runtime
           for device in items if device["isAvailable"] and device["name"].startswith("iPhone")]
if not devices:
    sys.exit(f"No hay un simulador de iPhone con iOS {major}")
preferred = "iPhone 16 Pro" if major == 18 else "iPhone 17 Pro"
version, device = max(devices, key=lambda d: (d[1]["name"] == preferred, d[0], d[1]["name"]))
print(device["name"], "iOS", ".".join(map(str,version)), file=sys.stderr)
print(device["udid"])')"
python3 -c 'import subprocess,sys; subprocess.run(["xcrun","simctl","bootstatus",sys.argv[1],"-b"],check=True,timeout=900)' "$phone"
destination="platform=iOS Simulator,id=$phone"
measure_control() {
    bash "$root/tests/ios-launch/measure.sh" "$qa" "$destination"
}
if [[ "${MOCHI_LAUNCH_CONTROL:-}" == first ]]; then measure_control; fi
xcodebuild -quiet build-for-testing -project Mochi.xcodeproj -scheme Integration \
    -configuration Release -derivedDataPath "$qa/DD" -destination "$destination" \
    -parallel-testing-enabled NO
products="$qa/DD/Build/Products/Release-iphonesimulator"
test -x "$products/Mochi.app/Mochi"
# Both directories are in this invocation's temporary working tree.
mv "$products/Mochi.app" "$qa/rebuilt.app"
ditto -x -k "$archives/Mochi-0.2.0-iPhone-simulator-arm64.zip" "$products"
codesign --verify --deep "$products/Mochi.app"
shasum -a 256 "$archives/Mochi-0.2.0-iPhone-simulator-arm64.zip" "$products/Mochi.app/Mochi"
testplans=("$qa"/DD/Build/Products/*.xctestrun)
test -f "${testplans[0]}"
xcodebuild test-without-building -xctestrun "${testplans[0]}" -destination "$destination" \
    -resultBundlePath "$qa/Suite.xcresult" -parallel-testing-enabled NO
xcrun xcresulttool get test-results summary --path "$qa/Suite.xcresult" > "$root/build/iphone-qa/summary.json"
if xcrun xcresulttool get test-results metrics --path "$qa/Suite.xcresult" > "$root/build/iphone-qa/metrics.json"; then
    head -c 1500 "$root/build/iphone-qa/metrics.json"
fi
if [[ "${MOCHI_LAUNCH_CONTROL:-}" == last ]]; then measure_control; fi
