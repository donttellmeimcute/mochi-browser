"""Build a self-contained per-user MSI from the portable package's allowlist."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from uuid import UUID, uuid5
from xml.etree import ElementTree as ET
from zipfile import ZipFile
import os
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
FAMILY = UUID("8f05802d-220f-4fab-8ea9-e949e2d127f4")
WIX_URL = "https://github.com/wixtoolset/wix3/releases/download/wix3141rtm/wix314-binaries.zip"
WIX_HASH = "6ac824e1642d6f7277d0ed7ea09411a508f6116ba6fae0aa5f2c7daa2ff43d31"
WIX_FILES = (
    "candle.exe", "candle.exe.config", "light.exe", "light.exe.config", "darice.cub",
    "wix.dll", "wconsole.dll", "winterop.dll", "WixUIExtension.dll",
    "Microsoft.Deployment.Resources.dll", "Microsoft.Deployment.Compression.dll",
    "Microsoft.Deployment.Compression.Cab.dll", "Microsoft.Deployment.WindowsInstaller.dll",
)
REGISTRY = r"Software\Mochi Browser\Installer"


def wix_tools(cache, scratch):
    # Only the build host needs WiX. Verify even cached archives, then extract
    # the small set of tools into a fresh work directory outside the payload.
    cache.mkdir(exist_ok=True, parents=True)
    archive = cache / "wix3141.zip"
    if not archive.exists():
        with TemporaryDirectory(dir=cache) as tmp:
            temp = Path(tmp) / archive.name
            subprocess.run(["curl.exe", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
                            "--retry", "3", "--max-time", "180", WIX_URL, "-o", temp], check=True)
            if sha256(temp.read_bytes()).hexdigest() != WIX_HASH:
                raise ValueError("WiX download failed SHA-256 verification")
            temp.replace(archive)
    raw = archive.read_bytes()
    if sha256(raw).hexdigest() != WIX_HASH:
        raise ValueError("Check the cached WiX archive")
    tools = scratch / "wix"
    tools.mkdir()
    with ZipFile(BytesIO(raw)) as src:
        for name in WIX_FILES:
            (tools / name).write_bytes(src.read(name))
    return tools


def identity(kind, key):
    # Stable per target path across upgrades. Product codes vary by release.
    return str(uuid5(FAMILY, kind + ":" + key.casefold())).upper()


def payload(app, names, folder):
    if "Mochi.exe" not in names or len(names) != len({s.casefold() for s in names}):
        raise ValueError("Missing program or duplicate Windows path")
    include = ET.Element("Include", xmlns="http://schemas.microsoft.com/wix/2006/wi")
    directories = {PurePosixPath("."): include}
    components = []

    def directory(path):
        if path not in directories:
            uid = identity("directory", path.as_posix()).replace("-", "")
            directories[path] = ET.SubElement(directory(path.parent), "Directory", Id="D"+uid, Name=path.name)
        return directories[path]

    for relative in sorted(names):
        path = PurePosixPath(relative)
        if (not path.parts or path.is_absolute() or str(path) != relative or
                any(p in (".", "..") or not re.fullmatch(r"[A-Za-z0-9._ -]+", p) for p in path.parts)):
            raise ValueError("Invalid MSI path: " + relative)
        source = app / relative
        if not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(app):
            raise ValueError("File outside the package")
        guid = identity("file", relative)
        token = guid.replace("-", "")
        component = ET.SubElement(directory(path.parent), "Component", Id="C"+token, Guid=guid, Win64="yes")
        ET.SubElement(component, "File", Id="F"+token, Name=path.name, Source="$(var.App)/"+relative)
        # ICE38 requires a per-user HKCU key path for files in a profile.
        ET.SubElement(component, "RegistryValue", Root="HKCU", Key=REGISTRY, Name=token,
                      Type="integer", Value="1", KeyPath="yes")
        components.append(component)
    # Windows Installer removes only empty product directories. Never enumerate
    # or remove anything under the separate MochiBlood user profile.
    for i, node in enumerate(directories.values()):
        owner = node.find("Component")
        if owner is None:
            # An intermediate directory may contain only subdirectories. All
            # files belong to the same required feature, so a descendant can
            # own the cleanup rule if the target directory is explicit.
            owner = node.find(".//Component")
        ET.SubElement(owner, "RemoveFolder", Id="Empty"+str(i),
                      Directory=node.get("Id", "AppDir"), On="uninstall")
    ET.ElementTree(include).write(folder / "files.wxi", encoding="utf-8", xml_declaration=True)
    refs = ET.Element("Include", xmlns="http://schemas.microsoft.com/wix/2006/wi")
    for c in components:
        ET.SubElement(refs, "ComponentRef", Id=c.get("Id"))
    ET.ElementTree(refs).write(folder / "features.wxi", encoding="utf-8", xml_declaration=True)


def build_msi(app, names, dist, version, cache=None):
    if os.name != "nt":
        raise RuntimeError("Windows Installer packaging requires Windows x64 and PowerShell 7")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Windows Installer requires a three-part product version")
    source = ROOT / "tools" / "installer.wxs"
    output = dist / f"Mochi-{version}-windows-x64.msi"
    with TemporaryDirectory(prefix="mochi-msi-", dir=dist) as tmp:
        folder = Path(tmp).resolve()
        tools = wix_tools(cache or ROOT.parent / ".tools/cache", folder)
        payload(app, names, folder)
        subprocess.run(["pwsh.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-File",
                        ROOT / "tools/installer-art.ps1", "-Output", folder], check=True)
        obj = folder / "setup.wixobj"
        options = [f"-dVersion={version}", f"-dProductCode={identity('version',version)}",
                   f"-dUpgradeCode={str(FAMILY).upper()}", f"-dApp={app}", f"-dWork={folder}"]
        subprocess.run([tools / "candle.exe", "-nologo", "-wx", "-arch", "x64",
                        *options, "-out", obj, source], cwd=folder, check=True)
        msi = folder / output.name
        # This package rejects ALLUSERS. ICE91 only concerns distributing local
        # profile resources to multiple users in per-machine installations.
        subprocess.run([tools / "light.exe", "-nologo", "-wx", "-spdb", "-sice:ICE91",
                        "-ext", tools / "WixUIExtension.dll", "-cultures:es-es",
                        "-out", msi, obj], cwd=folder, check=True)
        if msi.read_bytes()[:8] != bytes.fromhex("D0CF11E0A1B11AE1"):
            raise ValueError("Missing Windows Installer database")
        msi.replace(output)
    print(f"{output.name}   {len(names)} files   {output.stat().st_size:,} bytes")
    return sha256(output.read_bytes()).hexdigest() + "  " + output.name
