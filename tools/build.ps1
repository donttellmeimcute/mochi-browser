# Build all targets from the same Blood package, with optional offline and browser tests.
[CmdletBinding()]
param(
    [string]$ToolRoot = (Join-Path $PSScriptRoot '..\..\.tools'),
    [switch]$Bootstrap,
    [switch]$Check,
    [switch]$BrowserTest,
    [switch]$Package,
    [switch]$Dev,
    [string]$Chromium = (Join-Path $PSScriptRoot '..\..\chromium')
)
$ErrorActionPreference = 'Stop'
if ($Package -and $Dev) { throw 'Para generar el instalador, omite -Dev.' }
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
if ($Bootstrap) { & "$PSScriptRoot\bootstrap.ps1" -ToolRoot $ToolRoot }
if (!(Test-Path (Join-Path $ToolRoot 'bin\blood.exe'))) {
    throw 'Falta el compilador local. Usa tools\build.ps1 -Bootstrap para preparar las dependencias.'
}
$ToolRoot = (Resolve-Path $ToolRoot).Path
$old = @{}
foreach ($name in 'PATH','LIB','BLOOD_JOBS','BLOOD_CC','BLOOD_CPU') {
    $old[$name] = [Environment]::GetEnvironmentVariable($name,'Process')
}
function Invoke-MochiBlood {
    & "$ToolRoot\bin\blood.exe" @args 2>&1 | ForEach-Object {
        $line = "$_"
        if ($line.Trim() -and $line -notmatch "Cannot use debug info for 'vcruntime.lib|^>>> failed to load reference .*libvcruntime") {
            Write-Host $line
        }
    }
    if ($LASTEXITCODE -ne 0) { throw "Falló blood $args" }
}
function Invoke-MochiTest {
    & python @args
    if ($LASTEXITCODE -ne 0) { throw "Falló python $args" }
}
Push-Location -LiteralPath $root
try {
    $env:PATH = "$ToolRoot\bin;$ToolRoot\llvm\bin;$env:PATH"
    $env:LIB = "$ToolRoot\static;$ToolRoot\lib"
    $env:BLOOD_JOBS = '3'
    $env:BLOOD_CPU = 'generic'
    $env:BLOOD_CC = "$ToolRoot\llvm\bin\clang-23.exe"
    New-Item -ItemType Directory -Force -Path 'build','out\Mochi' | Out-Null
    $mode = if ($Dev) { '--dev' } else { '--release' }
    Invoke-MochiBlood --version
    Invoke-MochiBlood check --all-errors
    if ($Check) {
        Invoke-MochiBlood test --engine vm
        Invoke-MochiBlood test --engine native
    }
    Invoke-MochiBlood build chromium_blood --emit cdylib $mode -o build/mochi_core.dll --emit-header build/mochi_core.h
    Invoke-MochiBlood build chromium_blood.main $mode -o out/Mochi/cb.exe
    & "$PSScriptRoot\desktop.ps1" -ToolRoot $ToolRoot
    if ($Check) {
        Invoke-MochiTest tests/core_api.py --dll out/Mochi/mochi_core.dll
        Invoke-MochiTest tests/wpt_url.py --chromium $Chromium --exe out/Mochi/cb.exe
        Invoke-MochiTest tests/params.py --chromium $Chromium --exe out/Mochi/cb.exe
    }
    if ($BrowserTest) {
        & "$PSScriptRoot\desktop.ps1" -ToolRoot $ToolRoot -Out build/qa -QA
        Invoke-MochiTest tests/run_desktop.py
    }
    if ($Package) {
        Invoke-MochiTest tools/package.py --tool-cache "$ToolRoot\cache"
        Write-Host "Instalador MSI y ZIP portátil listos en $root\dist"
    }
    Write-Host "Aplicación lista en $root\out\Mochi\Mochi.exe"
} finally {
    Pop-Location
    foreach ($name in $old.Keys) { [Environment]::SetEnvironmentVariable($name,$old[$name],'Process') }
}
