#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
root="$PWD"
out="$root/dist"
mkdir -p "$out"
xcode=(xcodebuild -quiet -project platforms/apple/Mochi.xcodeproj -derivedDataPath "$root/build/Apple")
build="$root/build/Apple/Build/Products"
release=0.2.0
case "${1:?mac, simulator, device, archive o project}" in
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
  archive)
    # Prepare a generic iPhone archive. No signing credentials go to the runner.
    archive="$root/build/MochiPhone.xcarchive"
    "${xcode[@]}" -scheme MochiPhone -configuration Release -destination 'generic/platform=iOS' \
      -archivePath "$archive" CODE_SIGNING_ALLOWED=NO ONLY_ACTIVE_ARCH=NO ARCHS=arm64 archive
    app="$archive/Products/Applications/Mochi.app"
    xcrun lipo "$app/Mochi" -verify_arch arm64
    xcrun vtool -show-build "$app/Mochi"
    xcrun vtool -show-build "$app/Mochi" | grep -Eq 'platform IOS$'
    python3 platforms/apple/verify-archive.py "$archive"
    ditto -c -k --norsrc --keepParent "$archive" "$out/MochiPhone-unsigned.xcarchive.zip"
    (cd "$out" && shasum -a 256 MochiPhone-unsigned.xcarchive.zip)
    ;;
  project)
    cd platforms/apple
    test -d Mochi.xcodeproj
    zip -q -r "$out/Mochi-$release-Xcode.zip" Generated Sources iOS Mochi.xcodeproj project.yml README.md \
       -x "*/xcuserdata/*" "*/.DS_Store" "*.xcuserstate"
    ;;
  *) exit 2 ;;
esac
