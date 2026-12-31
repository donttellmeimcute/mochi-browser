# Reproducible x64 toolchain for Windows. No installer, elevation or permanent PATH change.
param([string]$ToolRoot = (Join-Path $PSScriptRoot '..\..\.tools'))
$ErrorActionPreference = 'Stop'
if (-not $IsWindows -or ![Environment]::Is64BitProcess) { throw 'Usa PowerShell 7 x64 en Windows.' }
$ToolRoot = (New-Item -Force -ItemType Directory -Path $ToolRoot).FullName
function Get-MochiArchive([string]$Name, [string]$Source, [string]$Digest) {
    $file = Join-Path $ToolRoot $Name
    if (-not (Test-Path -LiteralPath $file)) {
        Write-Host "Descargando $Name"
        & curl.exe -fsSL --proto '=https' --proto-redir '=https' --retry 3 $Source --output "$file.part"
        if ($LASTEXITCODE -ne 0) { throw "Error al descargar $Name" }
        if ((Get-FileHash -LiteralPath "$file.part" -Algorithm SHA256).Hash -ne $Digest) {
            throw "No coincide el SHA-256 de $Name."
        }
        Move-Item -LiteralPath "$file.part" -Destination $file
    } elseif ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $Digest) {
        throw "El archivo local $file no coincide con el SHA-256 previsto."
    }
    $file
}
function Expand-MochiLibraries([string]$Path, [string]$Pattern, [string]$Destination) {
    $zip = [IO.Compression.ZipFile]::OpenRead($Path)
    try {
        foreach ($entry in $zip.Entries) {
            if ($entry.FullName -notmatch $Pattern) { continue }
            $file = Join-Path $Destination $entry.Name
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $file, $true)
        }
    } finally { $zip.Dispose() }
}
$blood = Get-MochiArchive 'blood.zip' 'https://github.com/anomalyco/blood/releases/download/v0.0.28/blood-0.0.28-windows-x86_64.zip' '096ab95093b94792736121437f43f5eed7a240d14030196c126db79dd1f6aa0b'
$llvm = Get-MochiArchive 'llvm.zip' 'https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-x86_64.zip' '3a8a99a53ba23f48e8f9c41214e3170a97aeb1b0b7d9dd2eb4e2c514669a2797'
$sdk = Get-MochiArchive 'sdk.zip' 'https://api.nuget.org/v3-flatcontainer/microsoft.windows.sdk.cpp.x64/10.0.26100.8249/microsoft.windows.sdk.cpp.x64.10.0.26100.8249.nupkg' 'dba411916afdd47c99fecdf7d5558df7679d291dc338746590ae9adf5fd0511b'
$base = 'https://download.visualstudio.microsoft.com/download/pr/67cf767c-5e71-47c2-a54a-cd5631e28942'
$hash = 'f01f701a7bcd9587a340898c851424f6a52bb913a70c185ff0d5bf0288c5831a'
$crt = Get-MochiArchive 'crt.vsix' "$base/$hash/Microsoft.VC.14.44.17.14.CRT.x64.Desktop.base.vsix" $hash
$hash = '9135b03c0df53c7a0aa9bef7230a1c2ff4263a0ee7baa7e419d034f484f6bb56'
$link = Get-MochiArchive 'link.vsix' "$base/$hash/Microsoft.VC.14.44.17.14.CRT.x64.Store.base.vsix" $hash
$wv = Get-MochiArchive 'wv.zip' 'https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/1.0.4402.50/microsoft.web.webview2.1.0.4402.50.nupkg' 'ce932a5fc2e49a050839434eec3d31f8ff0b7cb8e2ffcc79cb541b256f4b1f2b'
foreach ($dir in 'llvm\bin','lib','static','webview') {
    New-Item -Force -ItemType Directory -Path (Join-Path $ToolRoot $dir) | Out-Null
}
& tar.exe -xf $blood -C $ToolRoot
if ($LASTEXITCODE -ne 0) { throw 'Error al extraer Blood' }
Expand-MochiLibraries $llvm '^[^/]+/bin/(clang-23\.exe|ld\.lld\.exe|[^/]+\.dll)$' "$ToolRoot\llvm\bin"
Copy-Item -LiteralPath "$ToolRoot\llvm\bin\ld.lld.exe" -Destination "$ToolRoot\llvm\bin\lld-link.exe" -Force
Expand-MochiLibraries $sdk '^c/(um|ucrt)/x64/[^/]+\.lib$' "$ToolRoot\lib"
Expand-MochiLibraries $link '/lib/x64/(msvcrt|vcruntime|oldnames|legacy_stdio_definitions|legacy_stdio_wide_specifiers|iso_stdio_wide_specifiers|delayimp)\.lib$' "$ToolRoot\lib"
Expand-MochiLibraries $crt '/lib/x64/libvcruntime\.lib$' "$ToolRoot\lib"
# Use the static VCRuntime with the Windows Universal CRT. The test subprocesses
# don't need a machine-wide VC runtime or changes to the system search path.
Copy-Item -LiteralPath "$ToolRoot\lib\libvcruntime.lib" -Destination "$ToolRoot\static\vcruntime.lib" -Force
Expand-MochiLibraries $wv '^(lib/net462/Microsoft\.Web\.WebView2\.(Core|WinForms)\.dll|build/native/x64/WebView2Loader\.dll|LICENSE\.txt)$' "$ToolRoot\webview"
& "$ToolRoot\bin\blood.exe" --version
if ($LASTEXITCODE -ne 0) { throw 'No se pudo ejecutar Blood.' }
