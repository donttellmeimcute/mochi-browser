# Export portable resources from our vector sheet (tools/artwork.html).
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$base = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$out = Join-Path $base 'platforms\common'
$atlas = [Drawing.Bitmap]::new("$base\desktop\atlas.png")
$mascot = $atlas.Clone([Drawing.Rectangle]::new(0,0,1560,543),[Drawing.Imaging.PixelFormat]::Format32bppArgb)
$mascot.Save("$out\mascot.png", [Drawing.Imaging.ImageFormat]::Png)
$tile = [Drawing.Bitmap]::new(1024,1024,[Drawing.Imaging.PixelFormat]::Format24bppRgb)
$g = [Drawing.Graphics]::FromImage($tile)
$g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
$g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
$sky = [Drawing.Drawing2D.LinearGradientBrush]::new([Drawing.Rectangle]::new(0,0,1024,1024),
    [Drawing.Color]::FromArgb(255,223,233),[Drawing.Color]::FromArgb(255,158,196),90)
$grid = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(34,255,255,255))
$cream = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(255,241,248))
try {
    $g.FillRectangle($sky,0,0,1024,1024)
    for($x=-48; $x -lt 1024; $x+=192) {
        $g.FillRectangle($grid,$x,0,96,1024)
        $g.FillRectangle($grid,0,$x,1024,96)
    }
    $g.FillEllipse($cream,-390,731,770,830)
    $g.FillEllipse($cream,644,731,770,830)
    $g.FillEllipse($cream,98,852,830,500)
    $g.DrawImage($mascot, [Drawing.Rectangle]::new(-510,148,2044,712))
    $tile.Save("$out\icon.png", [Drawing.Imaging.ImageFormat]::Png)
} finally {
    foreach ($part in $sky,$grid,$cream,$g,$tile,$mascot,$atlas) { $part.Dispose() }
}
