"""Validate the unsigned device artifact before it leaves the build machine."""
from pathlib import Path
import hashlib
import json
import plistlib
import re
import sys


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def read_plist(path):
    with path.open("rb") as source:
        return plistlib.load(source)


def verify(archive):
    apps = archive / "Products/Applications"
    app = apps / "Mochi.app"
    require(list(apps.glob("*.app")) == [app], "Se esperaba solo Mochi.app")
    metadata = read_plist(archive / "Info.plist")["ApplicationProperties"]
    info = read_plist(app / "Info.plist")
    bundle_id = "io.github.donttellmeimcute.MochiPhone"
    require(metadata["ApplicationPath"] == "Applications/Mochi.app", "Ruta de app incorrecta")
    require(info["CFBundleIdentifier"] == metadata["CFBundleIdentifier"] == bundle_id,
            "El identificador del archivo no coincide con MochiPhone")
    require(info["CFBundleSupportedPlatforms"] == ["iPhoneOS"] and info["UIDeviceFamily"] == [1],
            "Se necesita un archivo para iPhone físico")
    require(info["DTPlatformName"] == "iphoneos" and int(info["DTXcode"]) >= 2600 and
            int(info["DTSDKName"].removeprefix("iphoneos").split(".")[0]) >= 26,
            "Se necesita Xcode 26 o posterior con el SDK de iOS 26 o posterior")
    require(info["CFBundleExecutable"] == "Mochi" and (app / "Mochi").is_file(),
            "Falta el ejecutable")
    require(info["CFBundleIcons"]["CFBundlePrimaryIcon"]["CFBundleIconName"] == "AppIcon"
            and (app / "Assets.car").is_file(), "Falta el catálogo de iconos")
    require("UILaunchScreen" in info and "UIApplicationSceneManifest" in info,
            "Falta la configuración de ventana o de inicio")
    require(info["ITSAppUsesNonExemptEncryption"] is False,
            "Revisar la declaración de cifrado de iOS")
    require(read_plist(app / "PrivacyInfo.xcprivacy")["NSPrivacyTracking"] is False,
            "Revisar el manifiesto de privacidad")
    for entry in archive.rglob("*"):
        require(not entry.is_symlink(), "El archivo contiene un enlace simbólico")
        require(entry.suffix.lower() not in {".p8", ".p12", ".pem", ".key", ".pfx", ".cer",
                                            ".mobileprovision", ".provisionprofile"}
                and entry.name not in {"_CodeSignature", ".env", "embedded.provisionprofile"},
                "El archivo sin firmar contiene material de firma o configuración privada")
    data = app / "MochiData"
    for name in ("hosts.json", "privacy.js", "placements.js", "video.js", "html_entity_names.csv",
                 "suffixes.dat", "licenses/FILTROS.txt", "mascot.png"):
        require((data / name).stat().st_size > 0, f"Falta el recurso {name}")
    groups = json.loads((data / "filters.json").read_text(encoding="utf-8"))
    require({g["kind"] for g in groups} == {"ads", "trackers"}, "Faltan filtros")
    for group in groups:
        name = group["name"]
        require(re.fullmatch(r"(ads|trackers)-[0-9]+", name), "Grupo de filtros inválido")
        raw = (data / (name + ".json")).read_bytes()
        require(hashlib.sha256(raw).hexdigest()[:20] == group["checksum"]
                and len(json.loads(raw)) == group["count"] > 0, f"Filtros incompletos en {name}")
    version, number = info["CFBundleShortVersionString"], info["CFBundleVersion"]
    print(f"PASS Mochi {version} ({number}), {info['DTSDKName']}, {sum(g['count'] for g in groups)} reglas")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
