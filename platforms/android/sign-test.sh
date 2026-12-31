#!/usr/bin/env bash
# Intended for a disposable runner. No production credentials needed or retained.
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077
folder="$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/mochi-sign.XXXXXXXX")"
key="$folder/test.p12"
trap 'rm -f "$key"; rmdir "$folder"' EXIT
export MOCHI_TEST_PASSWORD="$(openssl rand -hex 30)"
keytool -genkeypair -keystore "$key" -alias mochi -keyalg RSA -keysize 3072 -validity 730 \
    -storetype PKCS12 -storepass:env MOCHI_TEST_PASSWORD -dname 'CN=Mochi Test,O=Browser Preview' -noprompt
mkdir -p dist
apk="dist/Mochi-0.2.0-android-arm64.apk"
signer="$ANDROID_HOME/build-tools/35.0.0/apksigner"
"$signer" sign --ks "$key" --ks-pass env:MOCHI_TEST_PASSWORD --out "$apk" \
    platforms/android/app/build/outputs/apk/release/app-release-unsigned.apk
unset MOCHI_TEST_PASSWORD
"$signer" verify --verbose --print-certs "$apk"
"$ANDROID_HOME/build-tools/35.0.0/zipalign" -c -P 16 4 "$apk"
