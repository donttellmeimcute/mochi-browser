# Build native MSI dialog resources from Mochi's vector mark. No web assets.
param([Parameter(Mandatory)][string]$Output)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Drawing
$mark = Join-Path $Output 'mochi.ico'
& "$PSScriptRoot\icon.ps1" -Path $mark
$icon = [Drawing.Icon]::new($mark, 256, 256)

function Write-MochiSetupArtwork([bool]$Banner, [string]$Filename, [bool]$SideOnly = $false) {
    $height = if ($Banner) { 58 } else { 312 }
    $width = if ($Banner) { 493 } else { 158 }
    $canvasWidth = if ($SideOnly) { $width } else { 493 }
    $bitmap = [Drawing.Bitmap]::new($canvasWidth, $height, [Drawing.Imaging.PixelFormat]::Format24bppRgb)
    $g = [Drawing.Graphics]::FromImage($bitmap)
    $area = [Drawing.Rectangle]::new(0, 0, $width, $height)
    $pearl = [Drawing.Color]::FromArgb(255,246,249)
    $rose = [Drawing.Color]::FromArgb(255,204,222)
    $bg = [Drawing.Drawing2D.LinearGradientBrush]::new($area, $pearl, $rose, [single]48)
    $white = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(218,255,255,255))
    $blush = [Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(255,165,196))
    try {
        $g.Clear([Drawing.SystemColors]::Control)
        $g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
        $g.InterpolationMode = [Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
        $g.FillRectangle($bg, $area)
        $g.SetClip($area)
        if ($Banner) {
            $g.FillEllipse($white, 382,37,56,56)
            $g.FillEllipse($white, 412,25,78,70)
            $g.FillEllipse($white, 468,34,50,54)
            $g.DrawIcon($icon, [Drawing.Rectangle]::new(432,4,50,50))
        } else {
            $g.FillEllipse($white, -28,246,98,93)
            $g.FillEllipse($white, 27,222,111,125)
            $g.FillEllipse($white, 91,244,100,112)
            foreach ($dot in @(@(31,38,6),@(127,72,9),@(20,168,5),@(111,200,5),@(48,212,8),@(87,29,4))) {
                $g.FillEllipse($blush, $dot[0], $dot[1], $dot[2], $dot[2])
            }
            foreach ($location in @(@(44,74), @(131,170), @(105,47), @(30,198))) {
                $x = $location[0]
                $y = $location[1]
                $points = foreach ($d in @(@(0,-9),@(2,-2),@(7,0),@(2,2),@(0,9),@(-2,2),@(-7,0),@(-2,-2))) {
                    [Drawing.Point]::new(($x+$d[0]), ($y+$d[1]))
                }
                $g.FillPolygon($white, [Drawing.Point[]]$points)
            }
            $g.FillEllipse($white, 26,84,106,106)
            $g.DrawIcon($icon, [Drawing.Rectangle]::new(31,89,96,96))
        }
        $bitmap.Save((Join-Path $Output $Filename), [Drawing.Imaging.ImageFormat]::Bmp)
    } finally {
        foreach ($item in @($white,$blush,$bg,$g,$bitmap)) { $item.Dispose() }
    }
}
try {
    Write-MochiSetupArtwork $true 'banner.bmp'
    Write-MochiSetupArtwork $false 'welcome.bmp'
    Write-MochiSetupArtwork $false 'side.bmp' $true
} finally {
    $icon.Dispose()
}
