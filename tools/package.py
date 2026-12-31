"""Build the Windows installer, portable ZIP and corresponding source kit."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import argparse
import re
from installer import build_msi

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "out/Mochi"
DIST = ROOT / "dist"
# The platform application and shared Blood package have independent versions.
VERSION = re.search(r'<assemblyIdentity version="([0-9]+\.[0-9]+\.[0-9]+)\.0"',
                    (ROOT / "desktop/app.manifest").read_text(encoding="utf8")).group(1)
BINARY = {"Mochi.exe", "cb.exe", "mochi_core.dll", "WebView2Loader.dll",
          "Microsoft.Web.WebView2.Core.dll", "Microsoft.Web.WebView2.WinForms.dll"}
COMMON = {"README.md", "LICENSE", "THIRD_PARTY.md"}
TOP = COMMON | {".gitattributes", ".gitignore", "AGENTS.md", "main.blood", "package.blood"}
SOURCE = {"src": {"blood"}, "desktop": {"cs", "manifest", "png", "js"},
          "tests": {"cs", "py", "js", "cjs", "json", "mp4", "swift", "md", "html", "yml", "java", "sh"},
          "tools": {"py", "ps1", "html", "sh", "wxs"}}
SHARED = {"docs": {"md", "png", "json", "html"}, "licenses": {"md", "txt", ""}}
ASSETS = {"assets": {"csv", "txt", "dat"}}


def contents(base, tree):
    result = set()
    for directory, suffixes in tree.items():
        for item in (base / directory).rglob("*"):
            if item.is_dir() or "__pycache__" in item.parts:
                continue
            if (item.is_symlink() or not item.resolve().is_relative_to(base.resolve())
                    or item.suffix.removeprefix(".").lower() not in suffixes):
                raise ValueError(f"Unexpected item in the package: {item}")
            result.add(item.relative_to(base).as_posix())
    return result


def pack(label, prefix, base, names, dist=DIST):
    archive = dist / f"Mochi-{VERSION}-{label}.zip"
    stage = archive.with_suffix(".zip.part")
    with ZipFile(stage, "w") as output:
        for name in sorted(names):
            source = base / name
            if not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(base.resolve()):
                raise FileNotFoundError(source)
            # Avoid including local times, owners or platform metadata.
            entry = ZipInfo(f"{prefix}/{name}", (2026, 12, 31, 0, 0, 0))
            entry.create_system = 0
            entry.external_attr = 32
            output.writestr(entry, source.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(stage) as check:
        if check.testzip() is not None or len(check.namelist()) != len(names):
            raise ValueError("Incomplete archive")
    stage.replace(archive)
    print(f"{archive.name}   {len(names)} files   {archive.stat().st_size:,} bytes")
    return sha256(archive.read_bytes()).hexdigest() + "  " + archive.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=APP)
    parser.add_argument("--dist", type=Path, default=DIST)
    parser.add_argument("--tool-cache", type=Path, default=ROOT.parent / ".tools/cache")
    args = parser.parse_args()
    app, dist = args.app.resolve(strict=True), args.dist.resolve()
    dist.mkdir(exist_ok=True, parents=True)
    window = (ROOT / "desktop/Window.cs").read_text(encoding="utf8")
    if f'AssemblyFileVersion("{VERSION}.0")' not in window:
        raise ValueError("The manifest and Windows file version do not match")
    # The PE version resource is UTF-16LE. Reject an older executable or the
    # diagnostic build even if the filename was changed.
    binary = (app / "Mochi.exe").read_bytes()
    if ((VERSION + ".0").encode("utf-16-le") not in binary
            or (VERSION + "-qa").encode("utf-16-le") in binary):
        raise ValueError("Rebuild the release executable before packaging")
    shared = COMMON | contents(ROOT, SHARED)
    assets = contents(ROOT, ASSETS)
    if not {"docs/inicio.png", "docs/PRUEBAS.md", "docs/PORTING.md"} <= shared:
        raise ValueError("Missing documentation")
    files = {path: path for path in shared}
    files.update({path: path.removeprefix("assets/") for path in assets})
    files["licenses/WEBVIEW2-LICENSE.txt"] = "WEBVIEW2-LICENSE.txt"
    for source, target in files.items():
        if (ROOT / source).read_bytes() != (app / target).read_bytes():
            raise ValueError(f"Rebuild before packaging: {source} differs from {target}")
    if (app / "mochi_core.dll").read_bytes() != (ROOT / "build/mochi_core.dll").read_bytes():
        raise ValueError("Native DLL changed after the desktop build")
    app_names = shared | set(files.values()) | BINARY
    # The Windows source kit deliberately excludes generated projects, signing
    # materials and compiled files from the other operating systems. The complete
    # multi-platform tree is distributed by GitHub from the matching tag.
    source_names = TOP | shared | assets | contents(ROOT, SOURCE)
    hashes = [build_msi(app, app_names, dist, VERSION, args.tool_cache.resolve()),
              pack("windows-x64", "Mochi", app, app_names, dist),
              pack("fuentes", "chromium-blood", ROOT, source_names, dist)]
    (dist / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="ascii", newline="\n")
    print(*hashes, sep="\n")


if __name__ == "__main__":
    main()
