#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
root="$PWD"
out="$root/dist"
mkdir -p "$out"
xcode=(xcodebuild -quiet -project platforms/apple/Mochi.xcodeproj -derivedDataPath "$root/build/Apple")
build="$root/build/Apple/Build/Products"
release=0.2.0
case "${1:?mac, simulator, device o project}" in
  mac)
    "${xcode[@]}" -scheme MochiMac -configuration Release -destination 'generic/platform=macOS' \
      CODE_SIGNING_ALLOWED=NO ONLY_ACTIVE_ARCH=NO ARCHS="arm64 x86_64" build
    app="$build/Release/Mochi.app"
    xcrun lipo "$app/Contents/MacOS/Mochi" -verify_arch x86_64 arm64
    test -f "$app/Contents/Resources/MochiData/filters.json"
    test -f "$app/Contents/Frameworks/libmochi_core.dylib"
    codesign --force --sign - "$app/Contents/Frameworks/libmochi_core.dylib"
    codesign --force --sign - "$app"
    codesign --verify --deep --strict "$app"
    ditto -c -k --sequesterRsrc --keepParent "$app" "$out/Mochi-$release-macOS-universal.zip"
    ;;
  simulator)
    "${xcode[@]}" -scheme MochiPhone -configuration Release -destination 'generic/platform=iOS Simulator' \
      CODE_SIGNING_ALLOWED=NO ONLY_ACTIVE_ARCH=NO ARCHS=arm64 build
    app="$build/Release-iphonesimulator/Mochi.app"
    test -f "$app/MochiData/filters.json"
    codesign --force --sign - "$app"
    ditto -c -k --keepParent "$app" "$out/Mochi-$release-iPhone-simulator-arm64.zip"
    ;;
  device)
    "${xcode[@]}" -scheme MochiPhone -configuration Release -destination 'generic/platform=iOS' \
      CODE_SIGNING_ALLOWED=NO ONLY_ACTIVE_ARCH=NO ARCHS=arm64 build
    app="$build/Release-iphoneos/Mochi.app"
    xcrun lipo "$app/Mochi" -verify_arch arm64
    test -s "$app/MochiData/filters.json"
    file "$app/Mochi"
    ;;
  project)
    cd platforms/apple
    test -d Mochi.xcodeproj
    zip -q -r "$out/Mochi-$release-Xcode.zip" Generated Sources Mochi.xcodeproj project.yml README.md \
       -x "*/xcuserdata/*" "*/.DS_Store" "*.xcuserstate"
    ;;
  *) exit 2 ;;
esac
