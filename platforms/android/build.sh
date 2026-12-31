#!/usr/bin/env bash
# Produce an unsigned release APK. The CI smoke test adds a throwaway signature.
set -euo pipefail
cd "$(dirname "$0")/../.."
export ANDROID_HOME="${ANDROID_HOME:?Define ANDROID_HOME}"
if [[ -z "${ANDROID_NDK_HOME:-}" ]]; then
    ANDROID_NDK_HOME="$(ls -d "$ANDROID_HOME"/ndk/* | sort -V | tail -1)"
fi
export ANDROID_NDK_HOME
case "$(uname -s)" in
  Linux) host=linux-x86_64 ;;
  Darwin) host=darwin-x86_64 ;;
  *) exit 2 ;;
esac
bin="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/$host/bin"
core="$PWD/build/native/android-arm64"
work="$PWD/platforms/android/app/build/mochi"
lib="$work/lib/arm64-v8a"
mkdir -p "$lib" "$work/res/drawable-nodpi"
mkdir -p build/tests/document-start
javac --release 17 -d build/tests/document-start \
    platforms/android/app/src/main/java/io/github/donttellmeimcute/mochi/DocumentStart.java tests/portable/DocumentStartTest.java
java -cp build/tests/document-start io.github.donttellmeimcute.mochi.DocumentStartTest
javac --release 17 -d build/tests/document-start \
    platforms/android/app/src/main/java/io/github/donttellmeimcute/mochi/MediaPermission.java tests/portable/MediaPermissionTest.java
java -cp build/tests/document-start io.github.donttellmeimcute.mochi.MediaPermissionTest
bash tools/native.sh android-arm64
cp "$core/libmochi_core.so" "$lib/"
"$bin/aarch64-linux-android28-clang" -std=c11 -Wall -Wextra -Werror -fPIC -shared -O2 \
    -Wl,-z,max-page-size=16384 -Wl,-z,relro,-z,now -Wl,--no-undefined -Wl,-soname,libmochi_android.so \
    -I "$core" platforms/android/app/src/main/cpp/mochi.c -L "$core" -lmochi_core -o "$lib/libmochi_android.so"
for so in "$lib"/*.so; do
    "$bin/llvm-readelf" -d "$so" | grep -E 'SONAME|NEEDED'
    "$bin/llvm-readelf" -lW "$so" | awk '/ LOAD /{print $0; if ($NF=="0x1000" || $NF=="0x2000") bad=1}END{exit bad}'
done
python3 tools/portable_assets.py android "$work/assets"
cp platforms/common/icon.png "$work/res/drawable-nodpi/mochi_icon.png"
cp platforms/common/mascot.png "$work/res/drawable-nodpi/mascot.png"
base="${MOCHI_TOOL_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/mochi}"
gradle="$base/gradle-8.13/bin/gradle"
if [[ ! -x "$gradle" ]]; then
    mkdir -p "$base"
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 \
        https://services.gradle.org/distributions/gradle-8.13-bin.zip -o "$base/gradle-8.13.zip"
    echo "20f1b1176237254a6fc204d8434196fa11a4cfb387567519c61556e8710aed78  $base/gradle-8.13.zip" | shasum -a 256 -c -
    unzip -qo "$base/gradle-8.13.zip" -d "$base"
fi
"$gradle" --no-daemon --console=plain -p platforms/android :app:assembleRelease
apk="$PWD/platforms/android/app/build/outputs/apk/release/app-release-unsigned.apk"
"$ANDROID_HOME/build-tools/35.0.0/zipalign" -c -P 16 4 "$apk"
unzip -l "$apk" | grep -E 'mochi_.*.so|html_entity_names|easylist.txt|easyprivacy.txt'
