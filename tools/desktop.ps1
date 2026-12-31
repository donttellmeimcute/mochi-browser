param(
    [string]$ToolRoot = (Join-Path $PSScriptRoot '..\..\.tools'),
    [string]$Out = (Join-Path $PSScriptRoot '..\out\Mochi'),
    [string]$Core = (Join-Path $PSScriptRoot '..\build\mochi_core.dll'),
    [switch]$QA
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$wv = (Resolve-Path (Join-Path $ToolRoot 'webview')).Path
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$dir = (New-Item -Force -ItemType Directory -Path $Out).FullName
$icon = Join-Path $root 'build\mochi.ico'
if (-not (Test-Path $icon)) { & "$PSScriptRoot\icon.ps1" -Path $icon }
Copy-Item -LiteralPath $Core -Destination "$dir\mochi_core.dll" -Force
foreach ($name in 'Microsoft.Web.WebView2.Core.dll','Microsoft.Web.WebView2.WinForms.dll','WebView2Loader.dll') {
    Copy-Item -LiteralPath (Join-Path $wv $name) -Destination $dir -Force
}
Copy-Item -LiteralPath "$wv\LICENSE.txt" -Destination "$dir\WEBVIEW2-LICENSE.txt" -Force
Copy-Item -LiteralPath "$root\LICENSE","$root\assets\html_entity_names.csv","$root\assets\BLINK-LICENSE.txt" -Destination $dir -Force
Copy-Item -LiteralPath "$root\assets\lists" -Destination $dir -Recurse -Force
foreach ($folder in 'licenses','docs') {
    Copy-Item -LiteralPath "$root\$folder" -Destination $dir -Recurse -Force
}
foreach ($doc in 'README.md','THIRD_PARTY.md') {
    if (Test-Path "$root\$doc") { Copy-Item -LiteralPath "$root\$doc" -Destination $dir -Force }
}
$compilerArgs = @('/noconfig','/nologo','/target:winexe','/platform:x64','/optimize+','/utf8output','/codepage:65001',
    "/win32icon:$icon","/win32manifest:$root\desktop\app.manifest",
    '/r:System.dll','/r:System.Core.dll','/r:System.Windows.Forms.dll','/r:System.Drawing.dll','/r:System.Web.Extensions.dll',
    "/r:$wv\Microsoft.Web.WebView2.Core.dll","/r:$wv\Microsoft.Web.WebView2.WinForms.dll")
foreach ($asset in 'atlas.png','privacy.js','video.js','placements.js') {
    $compilerArgs += "/resource:$root\desktop\$asset,$asset"
}
if ($QA) {
    $compilerArgs += @('/define:QA',"/out:$dir\MochiQA.exe","$root\tests\DesktopQA.cs","$root\tests\YouTubeQA.cs","$root\tests\TwitchQA.cs","$root\tests\Streams.cs")
} else {
    $compilerArgs += "/out:$dir\Mochi.exe"
}
$compilerArgs += @("$root\desktop\Core.cs","$root\desktop\Window.cs","$root\desktop\ChromeSurface.cs","$root\desktop\Panels.cs","$root\desktop\Snapshot.cs")
& $csc @compilerArgs
if ($LASTEXITCODE -ne 0) { throw "Falló la compilación de la interfaz ($LASTEXITCODE)." }
