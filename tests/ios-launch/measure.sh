#!/usr/bin/env bash
# Reuse the simulator and XcodeGen already selected by test-delivered.sh.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
qa="${1:?test workspace}"
destination="${2:?simulator destination}"
case "$destination" in 'platform=iOS Simulator,id='*) ;; *) exit 2 ;; esac
out="$root/build/iphone-qa/control"
mkdir -p "$qa/control" "$out"
cp "$root/tests/ios-launch/"{Control.swift,project.yml} "$root/tests/portable/ReleaseTests.swift" "$qa/control/"
cd "$qa/control"
"$qa/xcodegen/bin/xcodegen" generate
xcodebuild -quiet test -project LaunchControl.xcodeproj -scheme ControlSuite \
    -configuration Release -derivedDataPath "$qa/ControlDD" -destination "$destination" \
    -parallel-testing-enabled NO -resultBundlePath "$qa/Control.xcresult"
xcrun xcresulttool get test-results summary --path "$qa/Control.xcresult" > "$out/summary.json"
xcrun xcresulttool get test-results metrics --path "$qa/Control.xcresult" > "$out/metrics.json"
head -c 1500 "$out/metrics.json"
