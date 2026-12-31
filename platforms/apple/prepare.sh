#!/usr/bin/env bash
# Build the libraries locally and generate a project with only relative paths.
set -euo pipefail
cd "$(dirname "$0")/../.."
ROOT="$PWD"
project="$ROOT/platforms/apple"
generated="$project/Generated"
mkdir -p "$generated"/{iphoneos,iphonesimulator,macos,Icons.xcassets/AppIcon.appiconset}
for target in macos-arm64 macos-x64 ios-arm64 ios-sim-arm64; do
    bash tools/native.sh "$target"
done
cp build/native/ios-arm64/libmochi_core.a "$generated/iphoneos/"
cp build/native/ios-sim-arm64/libmochi_core.a "$generated/iphonesimulator/"
cp build/native/macos-arm64/mochi_core.h "$generated/"
lib="$generated/macos/libmochi_core.dylib"
xcrun lipo -create build/native/macos-{arm64,x64}/libmochi_core.dylib -output "$lib"
xcrun install_name_tool -id @rpath/libmochi_core.dylib "$lib"
codesign --force --sign - "$lib"
xcrun lipo -verify_arch x86_64 arm64 "$lib"
python3 tools/portable_assets.py webkit "$generated/MochiData"
cp platforms/common/icon.png "$generated/Icons.xcassets/AppIcon.appiconset/Icon.png"
echo '{"info":{"version":1,"author":"xcode"}}' > "$generated/Icons.xcassets/Contents.json"
cat > "$generated/Icons.xcassets/AppIcon.appiconset/Contents.json" <<'JSON'
{"images":[{"idiom":"universal","platform":"ios","size":"1024x1024","filename":"Icon.png"}],
 "info":{"author":"xcode","version":1}}
JSON
icons="$ROOT/build/Mochi.iconset"
mkdir -p "$icons"
for n in 16 32 128 256 512; do
    sips -z "$n" "$n" platforms/common/icon.png --out "$icons/icon_${n}x${n}.png" > /dev/null
    large=$((n*2))
    sips -z "$large" "$large" platforms/common/icon.png --out "$icons/icon_${n}x${n}@2x.png" > /dev/null
done
iconutil -c icns "$icons" -o "$generated/Mochi.icns"
archive="$ROOT/build/xcodegen.zip"
curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 \
    https://github.com/yonaskolb/XcodeGen/releases/download/2.49.1/xcodegen.zip -o "$archive"
echo "85a9fc411a8d0c1679093b9cd56f6cc4d6b360758eb8a0819cc730e10730f63b  $archive" | shasum -a 256 -c -
unzip -qo "$archive" -d "$ROOT/build"
cd "$project"
"$ROOT/build/xcodegen/bin/xcodegen" generate
xcodebuild -project Mochi.xcodeproj -list
