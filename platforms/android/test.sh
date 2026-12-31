#!/usr/bin/env bash
# Single-use, locally created emulator. No user devices or installed SDK profiles.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$ANDROID_HOME/cmdline-tools/latest/bin:$PATH"
image="system-images;android-${MOCHI_API:-35};google_apis;x86_64"
if [[ -n "${GITHUB_ACTIONS:-}" && ! -w /dev/kvm ]]; then
    sudo setfacl -m "u:$USER:rw" /dev/kvm
fi
export ANDROID_AVD_HOME="$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/mochi-avd.XXXXXXXX")"
export ANDROID_SERIAL=emulator-5582
if adb devices | grep -q "^$ANDROID_SERIAL[[:space:]]"; then
    echo "El puerto reservado para la prueba ya está ocupado." >&2
    exit 2
fi
mkdir -p build/captures
sdkmanager "$image" "emulator" > build/system-images.log
echo no | avdmanager create avd -n Mochi -k "$image" --device pixel_6
python3 tests/portable/fixture.py &
server=$!
emulator -avd Mochi -port 5582 -memory 3072 -cores 4 -no-window -no-boot-anim -no-snapshot -no-audio \
    -camera-back none -camera-front none -gpu swiftshader_indirect -accel on \
    > build/emulator.log 2>&1 &
pid=$!
cleanup() {
    if [[ "$?" != "0" ]]; then
        tail -30 build/emulator.log
        if kill -0 "$pid" 2>/dev/null; then
            adb logcat -b crash -d -t 50 || true
            adb logcat -d -s Mochi:E || true
            adb exec-out screencap -p > build/captures/error.png || true
        fi
    fi
    kill "$pid" "$server" 2>/dev/null || true
}
trap cleanup EXIT
for i in {1..150}; do
    kill -0 "$pid"
    if [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" == 1 ]]; then break; fi
    sleep 2
done
adb shell getprop ro.product.cpu.abilist
adb shell wm size 1080x2280
adb shell wm density 420
adb shell input keyevent 82
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
adb reverse tcp:18756 tcp:18756
if [[ "${MOCHI_TIMING:-}" = 1 && "${GITHUB_ACTIONS:-}" = true ]]; then
    adb install build/stock.apk
fi
adb install dist/Mochi-0.2.0-android-arm64.apk
# Limit launcher recovery to this disposable virtual device.
MOCHI_DISPOSABLE_AVD=1 python3 tests/portable/android_ui.py
