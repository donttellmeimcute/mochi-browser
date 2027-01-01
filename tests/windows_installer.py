"""Check Mochi's MSI database without installing. Full install tests run on disposable Windows runners."""
import argparse
import ctypes as ct
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from installer import FAMILY, build_msi, identity
from package import VERSION

if sys.platform != "win32":
    raise SystemExit("Windows Installer tests require Windows")
if not __debug__:
    raise SystemExit("These tests need Python assertions")

msi = ct.WinDLL("msi.dll")
prefix = "Mochi-" + VERSION + "-windows-x64"
product = "{" + identity("version", VERSION) + "}"
upgrade = "{" + str(FAMILY).upper() + "}"


def check(status):
    if status:
        raise ct.WinError(status)


def query(db, table, *fields):
    sql = "SELECT " + ", ".join(chr(96)+f+chr(96) for f in fields) + " FROM " + chr(96)+table+chr(96)
    view, result = ct.c_uint(), []
    check(msi.MsiDatabaseOpenViewW(db, sql, ct.byref(view)))
    try:
        check(msi.MsiViewExecute(view, 0))
        while True:
            record = ct.c_uint()
            status = msi.MsiViewFetch(view, ct.byref(record))
            if status == 259:  # ERROR_NO_MORE_ITEMS
                return result
            check(status)
            try:
                values = []
                for i in range(1, len(fields)+1):
                    buf = ct.create_unicode_buffer(4096)
                    size = ct.c_uint(len(buf))
                    check(msi.MsiRecordGetStringW(record, i, buf, ct.byref(size)))
                    values.append(buf.value)
                result.append(tuple(values))
            finally:
                msi.MsiCloseHandle(record)
    finally:
        msi.MsiCloseHandle(view)


def inspect(path, expected):
    db = ct.c_uint()
    check(msi.MsiOpenDatabaseW(str(path), None, ct.byref(db)))
    try:
        prop = dict(query(db, "Property", "Property", "Value"))
        assert prop["ProductCode"] == product and prop["ProductVersion"] == VERSION
        assert prop["UpgradeCode"] == upgrade and prop["ProductLanguage"] == "3082"
        assert not prop.get("ALLUSERS") and not prop.get("MSIINSTALLPERUSER")
        assert prop["ProductName"] == "Mochi Browser" and prop["ARPPRODUCTICON"] == "Mochi.ico"
        assert "MOCHI_DESKTOP" not in prop and not prop.get("ARPNOREMOVE") and not prop.get("ARPSYSTEMCOMPONENT")
        assert all(code == upgrade for code, in query(db, "Upgrade", "UpgradeCode"))
        cabs = query(db, "Media", "Cabinet")
        assert len(cabs) == 1 and cabs[0][0].startswith("#")
        assert dict(query(db, "Directory", "Directory", "Directory_Parent"))["AppDir"] == "LocalAppDataFolder"
        components = {cid: (folder, flags, key) for cid,folder,flags,key in
                      query(db,"Component","Component","Directory_","Attributes","KeyPath")}
        registry = {name:(root,key) for name,root,key in query(db,"Registry","Registry","Root","Key")}
        assert {v[1] for v in registry.values()} == {r"Software\Mochi Browser\Installer"}
        for folder, flags, key in components.values():
            assert int(flags) & 256 and int(flags) & 4 and registry[key][0] == "1"
        dirs = {did: (par, name.split("|")[-1]) for did,par,name in
                query(db, "Directory", "Directory", "Directory_Parent", "DefaultDir")}
        assert dirs["AppDir"] == ("LocalAppDataFolder", "Mochi Browser")
        app_dirs = {"AppDir"}
        files = {}
        for cid, filename, size in query(db,"File","Component_","FileName","FileSize"):
            rel = PurePosixPath(filename.split("|")[-1])
            directory = components[cid][0]
            while directory != "AppDir":
                app_dirs.add(directory)
                directory, part = dirs[directory]
                rel = PurePosixPath(part) / rel
            assert rel.as_posix() not in files
            files[rel.as_posix()] = int(size)
        assert files == expected, (set(files) ^ set(expected), "file or size mismatch")
        cleanup = query(db, "RemoveFile", "DirProperty", "FileName", "InstallMode")
        assert sorted(cleanup) == sorted((d, "", "2") for d in app_dirs), cleanup
        assert "Mochi.exe" in files and "mochi_core.dll" in files and "MochiQA.exe" not in files
        shortcuts = query(db, "Shortcut", "Directory_", "Target", "WkDir")
        assert sorted(shortcuts) == [(d, "[AppDir]Mochi.exe", "AppDir")
                                     for d in ["DesktopFolder", "ProgramMenuFolder"]]
        assert all(not f for f, in query(db, "RemoveFile", "FileName"))
        controls = {name: (kind, int(x), int(y), int(x)+int(w), int(y)+int(h))
                    for dialog,name,kind,x,y,w,h in query(db,"Control","Dialog_","Control","Type","X","Y","Width","Height")
                    if dialog == "MochiSetup"}
        assert controls["Desktop"][0] == "CheckBox" and controls["Go"][0] == "PushButton"
        assert controls["Art"][0] == "Bitmap"
        for name, (kind, left, top, right, bottom) in controls.items():
            if kind in ("Text","CheckBox","PushButton"):
                assert controls["Art"][3] <= left, (name, "setup illustration overlaps control")
                assert right <= 370 and bottom <= 270
        print("PASS installer artwork clear of all welcome text and controls")
        # Only built-in Installer actions can touch the computer.
        tables = {t for t, in query(db, "_Tables", "Name")}
        if "CustomAction" in tables:
            assert all(int(code) & 63 in (19, 51) for code, in query(db, "CustomAction", "Type"))
        for table in ["InstallUISequence", "InstallExecuteSequence"]:
            seq = {a: int(n) for a,n in query(db,table,"Action","Sequence")}
            assert seq["AppSearch"] < seq["LaunchConditions"] < seq["CostFinalize"]
            if table == "InstallUISequence":
                assert seq["CostFinalize"] < seq["MochiSetup"] < seq["ProgressDlg"] < seq["ExecuteAction"]
            else:
                assert seq["InstallInitialize"] < seq["RemoveExistingProducts"] < seq["InstallFiles"]
        print("PASS per-user Windows x64 MSI, Spanish UI, embedded cabinet,", len(files), "files, upgrades and shortcuts")
    finally:
        msi.MsiCloseHandle(db)


def run_installer(work, step, *args, expected=0):
    log = work / (step+".log")
    cmd = [Path(os.environ["WINDIR"])/"System32/msiexec.exe", *args, "/qn", "/norestart", "/l*v", log]
    result = subprocess.run(cmd, timeout=150)
    if result.returncode != expected:
        if log.exists():
            content = log.read_bytes()
            contents = content.decode("utf-16" if content.startswith(b"\xff\xfe") else "mbcs", errors="replace")
            hints = [line[:220] for line in contents.splitlines()
                     if any(k in line for k in ("Return value 3", "Error 1", "Error 2", "necesita", "Instala Microsoft"))]
            print(*hints[-8:], sep="\n")
        raise RuntimeError(step, result.returncode, expected)
    print("PASS", step, result.returncode)


def shortcut_target(path):
    command = ("$w = New-Object -ComObject WScript.Shell; "
               "Write-Output $w.CreateShortcut($env:MOCHI_LINK).TargetPath")
    return Path(subprocess.check_output(["pwsh","-NoProfile","-NonInteractive","-Command",command],
                                        env={**os.environ, "MOCHI_LINK": str(path)}, text=True).strip())


def verify_installed(home, expected):
    actual = {f.relative_to(home).as_posix(): sha256(f.read_bytes()).hexdigest()
              for f in home.rglob("*") if f.is_file()}
    assert actual == expected, ("Unexpected installed file contents", set(actual)^set(expected))
    assert msi.MsiQueryProductStateW(product) == 5
    print("PASS installed files match the portable ZIP byte for byte")


def installed_property(key):
    # Windows Installer owns its registration. Its physical registry paths
    # vary by context and need not include a conventional HKCU Uninstall key.
    value = ct.create_unicode_buffer(1024)
    length = ct.c_uint(len(value))
    check(msi.MsiGetProductInfoW(product, key, value, ct.byref(length)))
    return value.value


def smoke(path, expected):
    # Real install/repair/upgrade/removal. Never run on the developer's profile.
    if (os.environ.get("GITHUB_ACTIONS") != "true" or
            os.environ.get("MOCHI_RUNNER_KIND") != "github-hosted" or
            os.environ.get("RUNNER_OS") != "Windows"):
        raise SystemExit("Use a fresh, GitHub-hosted Windows runner for --install")
    from startup_release import measure
    from statistics import median
    from urllib.request import urlopen
    appdata = Path(os.environ["LOCALAPPDATA"])
    home, profile = appdata / "Mochi Browser", appdata / "MochiBlood"
    start = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Mochi Browser.lnk"
    desktop = Path(os.environ["USERPROFILE"]) / "Desktop/Mochi Browser.lnk"
    prefs = profile / "preferencias.json"
    previous = "0.0.1"
    former = "{" + identity("version", previous) + "}"
    assert previous != VERSION
    assert all(msi.MsiQueryProductStateW(guid) == -1 for guid in (product, former))
    assert not any(p.exists() for p in (home, profile, start, desktop))
    profile.mkdir()
    sample = b'{"bookmarks":[{"url":"https://example.org/","title":"Mochi"}],"search":"Google"}'
    prefs.write_bytes(sample)
    with TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp)
        # A disposable predecessor with an obsolete file exercises the actual
        # major-upgrade path without distributing or executing an old binary.
        fixture = work / "prior"
        fixture.mkdir()
        (fixture/"Mochi.exe").write_bytes(b"Mochi upgrade fixture")
        (fixture/"obsolete.txt").write_bytes(b"old")
        nested = Path("OldAssets/themes/old.txt")
        (fixture/nested).parent.mkdir(parents=True)
        (fixture/nested).write_bytes(b"obsolete theme")
        build_msi(fixture, {"Mochi.exe", "obsolete.txt", nested.as_posix()}, work, previous)
        prior = work / f"Mochi-{previous}-windows-x64.msi"
        run_installer(work, "prior", "/i", prior, "MOCHI_DESKTOP=1")
        assert (home/"obsolete.txt").exists() and start.is_file() and desktop.is_file()
        assert (home/nested).read_bytes() == b"obsolete theme"
        run_installer(work, "upgrade", "/i", path)
        verify_installed(home, expected)
        assert msi.MsiQueryProductStateW(former) == -1
        assert not (home/"obsolete.txt").exists() and prefs.read_bytes() == sample
        assert not (home/"OldAssets").exists()
        print("PASS old nested folders removed on upgrade")
        assert all(shortcut_target(shortcut) == home/"Mochi.exe" for shortcut in (start, desktop))
        print("PASS old files removed, both shortcuts point to Mochi and preferences preserved")
        run_installer(work, "reject-downgrade", "/i", prior, expected=1603)
        verify_installed(home, expected)
        target = home/"lists/mochi-ads.txt"
        assert target.is_file()
        target.unlink()
        run_installer(work, "repair", "/fa", product)
        verify_installed(home, expected)
        run_installer(work, "remove", "/x", product)
        assert not any(p.exists() for p in (start, desktop, home))
        assert msi.MsiQueryProductStateW(product) == -1 and prefs.read_bytes() == sample
        # Exercise an already shipped per-user package, pinned by digest.
        shipped_version = "0.1.2"
        shipped_product = "{" + identity("version", shipped_version) + "}"
        assert shipped_product != product and msi.MsiQueryProductStateW(shipped_product) == -1
        shipped = work / "Mochi-0.1.2-windows-x64.msi"
        base = "https://github.com/donttellmeimcute/mochi-browser/releases/download/v0.2.0-preview.6/"
        with urlopen(base+shipped.name, timeout=90) as response:
            binary = response.read(6_181_823)
        assert sha256(binary).hexdigest() == "1f1df4a93931a13772696bf3b20a6531a88b7639a54499c992bd8e57e4d0bd72"
        shipped.write_bytes(binary)
        run_installer(work, "published-0.1.2", "/i", shipped)
        assert msi.MsiQueryProductStateW(shipped_product) == 5
        assert start.is_file() and not desktop.exists() and prefs.read_bytes() == sample
        run_installer(work, "upgrade-published", "/i", path)
        assert msi.MsiQueryProductStateW(shipped_product) == -1
        verify_installed(home, expected)
        assert start.is_file() and not desktop.exists() and prefs.read_bytes() == sample
        assert installed_property("VersionString") == VERSION
        run_installer(work, "remove-upgrade", "/x", product)
        assert not any(p.exists() for p in (start, desktop, home))
        run_installer(work, "clean-install", "/i", path)
        verify_installed(home, expected)
        assert start.is_file() and shortcut_target(start) == home/"Mochi.exe" and not desktop.exists()
        assert prefs.read_bytes() == sample
        # Keep the installer test marker out of the browser's first-run test.
        prefs.rename(profile/"preserved.json")
        assert installed_property("InstalledProductName") == "Mochi Browser"
        assert installed_property("VersionString") == VERSION
        assert installed_property("AssignmentType") == "0"
        print("PASS start menu, opt-in desktop link, per-user Windows Installer registration")
        times = [measure(home/"Mochi.exe")["interactive"] for _ in range(11)]
        print("PASS installed interactive home", times, "median restart", median(times[1:]))
        run_installer(work, "uninstall", "/x", product)
        assert not any(p.exists() for p in (start, desktop, home))
        assert msi.MsiQueryProductStateW(product) == -1
        assert (profile/"preserved.json").read_bytes() == sample
        print("PASS uninstall retained user data and removed only the packaged application")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=ROOT/"dist")
    parser.add_argument("--install", action="store_true", help="Run in a disposable GitHub-hosted Windows job")
    options = parser.parse_args()
    dist = options.dist.resolve()
    setup = dist / (prefix+".msi")
    portable = dist / (prefix+".zip")
    sums = {n: h for h,n in (l.split(None,1) for l in
            (dist/"SHA256SUMS.txt").read_text(encoding="ascii").splitlines() if l.strip())}
    for f in (setup, portable):
        assert sha256(f.read_bytes()).hexdigest() == sums[f.name]
    with ZipFile(portable) as archive:
        assert not archive.testzip() and len(set(archive.namelist())) == len(archive.namelist())
        assert all(n.startswith("Mochi/") and ".." not in PurePosixPath(n).parts for n in archive.namelist())
        sizes = {f.filename[6:]: f.file_size for f in archive.infolist()}
        hashes = {n[6:]: sha256(archive.read(n)).hexdigest() for n in archive.namelist()}
    inspect(setup, sizes)
    if options.install:
        smoke(setup, hashes)


if __name__ == "__main__":
    main()
