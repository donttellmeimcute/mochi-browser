"""Pack the portable app and the matching, independently buildable sources."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import re

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "out/Mochi"
DIST = ROOT / "dist"
VERSION = re.search(r'version:\s*"([0-9.]+)"', (ROOT / "package.blood").read_text()).group(1)
BINARY = {"Mochi.exe", "cb.exe", "mochi_core.dll", "WebView2Loader.dll",
          "Microsoft.Web.WebView2.Core.dll", "Microsoft.Web.WebView2.WinForms.dll"}
COMMON = {"README.md", "LICENSE", "THIRD_PARTY.md"}
TOP = COMMON | {".gitattributes", ".gitignore", "AGENTS.md", "main.blood", "package.blood"}
SOURCE = {"src": {"blood"}, "desktop": {"cs", "manifest", "png", "js"},
          "tests": {"cs", "py", "js", "json", "mp4", "swift", "md", "html"}, "tools": {"py", "ps1", "html", "sh"}}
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


def pack(label, prefix, base, names):
    archive = DIST / f"Mochi-{VERSION}-{label}.zip"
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
    DIST.mkdir(exist_ok=True)
    shared = COMMON | contents(ROOT, SHARED)
    assets = contents(ROOT, ASSETS)
    if not {"docs/inicio.png", "docs/PRUEBAS.md", "docs/PORTING.md"} <= shared:
        raise ValueError("Missing documentation")
    files = {path: path for path in shared}
    files.update({path: path.removeprefix("assets/") for path in assets})
    files["licenses/WEBVIEW2-LICENSE.txt"] = "WEBVIEW2-LICENSE.txt"
    for source, target in files.items():
        if (ROOT / source).read_bytes() != (APP / target).read_bytes():
            raise ValueError(f"Rebuild before packaging: {source} differs from {target}")
    if (APP / "mochi_core.dll").read_bytes() != (ROOT / "build/mochi_core.dll").read_bytes():
        raise ValueError("Native DLL changed after the desktop build")
    app_names = shared | set(files.values()) | BINARY
    # The Windows source kit deliberately excludes generated projects, signing
    # materials and compiled files from the other operating systems. The complete
    # multi-platform tree is distributed by GitHub from the matching tag.
    source_names = TOP | shared | assets | contents(ROOT, SOURCE)
    hashes = [pack("windows-x64", "Mochi", APP, app_names),
              pack("fuentes", "chromium-blood", ROOT, source_names)]
    (DIST / "SHA256SUMS.txt").write_text("\n".join(hashes) + "\n", encoding="ascii", newline="\n")
    print(*hashes, sep="\n")


if __name__ == "__main__":
    main()
