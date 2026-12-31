# Draw the Mochi icon as an original vector mark, then package it as PNG-in-ICO.
param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$bmp = [Drawing.Bitmap]::new(256,256)
$g = [Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [Drawing.Drawing2D.SmoothingMode]::AntiAlias
function New-MochiBrush([string]$Hex) {
    [Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($Hex))
}
$pink = New-MochiBrush '#F575A6'
$milk = New-MochiBrush '#FFFBF7'
$ink = New-MochiBrush '#6F3750'
$blush = New-MochiBrush '#FFAFCA'
$g.FillEllipse($pink, 3, 3, 250, 250)
$g.FillEllipse($milk, 58, 30, 54, 116)
$g.FillEllipse($milk, 144, 30, 54, 116)
$g.FillEllipse($blush, 73, 46, 24, 65)
$g.FillEllipse($blush, 159, 46, 24, 65)
$g.FillEllipse($milk, 28, 86, 200, 141)
$g.FillEllipse($ink, 75, 140, 19, 27)
$g.FillEllipse($ink, 162, 140, 19, 27)
$g.FillEllipse($blush, 48, 169, 34, 17)
$g.FillEllipse($blush, 174, 169, 34, 17)
$pen = [Drawing.Pen]::new($ink, 6)
$pen.StartCap = $pen.EndCap = [Drawing.Drawing2D.LineCap]::Round
$g.DrawArc($pen, 113, 154, 15, 12, 0, 180)
$g.DrawArc($pen, 128, 154, 15, 12, 0, 180)
$stream = [IO.MemoryStream]::new()
$bmp.Save($stream, [Drawing.Imaging.ImageFormat]::Png)
$file = [IO.BinaryWriter]::new([IO.File]::Create($Path))
try {
    $file.Write([byte[]](0,0,1,0,1,0,0,0,0,0,1,0,32,0))
    $file.Write([uint32]$stream.Length)
    $file.Write([uint32]22)
    $file.Write($stream.ToArray())
} finally {
    foreach ($item in @($file,$stream,$pen,$pink,$milk,$ink,$blush,$g,$bmp)) { $item.Dispose() }
}
