#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
src="$PWD/build/mochi-linux"
out="$PWD/dist"
version=0.2.0-2
architecture="$(dpkg --print-architecture)"
mkdir -p "$out"
stage="$(mktemp -d "$PWD/build/linux-package.XXXXXX")"
prefix="$stage/usr"
mkdir -p "$prefix/bin" "$prefix/lib/mochi-browser" "$prefix/share/applications" \
         "$prefix/share/icons/hicolor/512x512/apps" "$stage/DEBIAN"
# Include only the runtime files, never a user profile or a bytecode cache.
cp "$src"/{engine.py,filters.py,mochi.py,protected_media.py,libmochi_core.so} "$prefix/lib/mochi-browser/"
cp -R "$src/resources" "$prefix/lib/mochi-browser/"
cat > "$prefix/bin/mochi-browser" <<'SH'
#!/bin/sh
exec /usr/bin/python3 -B /usr/lib/mochi-browser/mochi.py "$@"
SH
chmod 755 "$prefix/bin/mochi-browser"
cat > "$prefix/share/applications/mochi-browser.desktop" <<'DE'
[Desktop Entry]
Type=Application
Name=Mochi
Comment=Navegador con núcleo Blood y protección local
Exec=mochi-browser %u
Icon=mochi-browser
Terminal=false
Categories=Network;WebBrowser;
MimeType=x-scheme-handler/http;x-scheme-handler/https;
StartupNotify=true
DE
/usr/bin/python3 - "$src/resources/icon.png" "$prefix/share/icons/hicolor/512x512/apps/mochi-browser.png" <<'PY'
import gi, sys
gi.require_version("GdkPixbuf","2.0")
from gi.repository import GdkPixbuf
GdkPixbuf.Pixbuf.new_from_file_at_scale(sys.argv[1],512,512,True).savev(sys.argv[2],"png",[],[])
PY
cat > "$stage/DEBIAN/control" <<EOF
Package: mochi-browser
Version: $version
Architecture: $architecture
Maintainer: Mochi Browser <24362190+donttellmeimcute@users.noreply.github.com>
Section: web
Priority: optional
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0, gir1.2-webkit2-4.1 (>= 2.40), libc6
Recommends: gstreamer1.0-libav, gstreamer1.0-plugins-good, gstreamer1.0-plugins-bad
Homepage: https://github.com/donttellmeimcute/mochi-browser
Description: Mochi, navegador en Blood para GTK
 Interfaz nativa, perfil temporal, filtro de contenido WebKit y lector.
EOF
dpkg-deb --root-owner-group --build "$stage" "$out/mochi-browser_${version}_${architecture}.deb"
mkdir -p "$stage/portable/Mochi"
cp -R "$prefix/lib/mochi-browser/." "$stage/portable/Mochi/"
cat > "$stage/portable/Mochi/mochi-browser" <<'SH'
#!/bin/sh
exec /usr/bin/python3 -B "$(dirname "$0")/mochi.py" "$@"
SH
chmod 755 "$stage/portable/Mochi/mochi-browser"
tar czf "$out/Mochi-$version-linux-$architecture.tar.gz" -C "$stage/portable" Mochi
