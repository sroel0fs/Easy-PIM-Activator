# PIM Activator - activate Microsoft Entra PIM roles.
# Copyright (C) 2026 PIM Activator contributors
# SPDX-License-Identifier: GPL-3.0-only
#
# This program is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License version 3 as published by the Free
# Software Foundation.
#
# This program is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
# PARTICULAR PURPOSE. See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along with
# this program (see the LICENSE file). If not, see <https://www.gnu.org/licenses/>.
# Builds dist\PimActivator-<version>.exe with the .NET Framework compiler (no SDK needed). ASCII only.
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$version = (Get-Content (Join-Path $root "VERSION") -Raw).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw "VERSION must look like 1.2.3" }

$csc = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) { throw "csc.exe not found: $csc" }
$wpf = Join-Path $env:WINDIR "Microsoft.NET\Framework64\v4.0.30319\WPF"

# --- generated version file
$gen = Join-Path $root "src\AppInfo.g.cs"
$code = @"
using System.Reflection;
[assembly: AssemblyTitle("PIM Activator")]
[assembly: AssemblyProduct("PIM Activator")]
[assembly: AssemblyVersion("$version.0")]
[assembly: AssemblyFileVersion("$version.0")]
[assembly: AssemblyInformationalVersion("$version")]
[assembly: System.Runtime.Versioning.TargetFramework(".NETFramework,Version=v4.8", FrameworkDisplayName = ".NET Framework 4.8")]
namespace PimActivator { public static class AppInfo { public const string Version = "$version"; } }
"@
[System.IO.File]::WriteAllText($gen, $code, (New-Object System.Text.UTF8Encoding($false)))

# --- icon: white "P" on the signal-gradient tile (PNG-in-ICO). Also writes assetspp-icon.png for the window icon.
Add-Type -AssemblyName System.Drawing
$icoPath = Join-Path $root "assets\app.ico"
$D2 = [System.Drawing.Drawing2D.LinearGradientBrush]

function New-RoundRect([single]$x, [single]$y, [single]$w, [single]$h, [single]$r) {
    $p = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $r * 2
    $p.AddArc($x, $y, $d, $d, 180, 90); $p.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $p.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90); $p.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $p.CloseFigure()
    return $p
}

function New-SignalBrush([single]$s) {
    $rect = New-Object System.Drawing.RectangleF 0, 0, $s, $s
    $b = New-Object System.Drawing.Drawing2D.LinearGradientBrush $rect, ([System.Drawing.Color]::FromArgb(210, 21, 35)), ([System.Drawing.Color]::FromArgb(255, 46, 147)), 45.0
    $cb = New-Object System.Drawing.Drawing2D.ColorBlend 3
    $cb.Colors = [System.Drawing.Color]::FromArgb(210, 21, 35), [System.Drawing.Color]::FromArgb(255, 59, 74), [System.Drawing.Color]::FromArgb(255, 46, 147)
    $cb.Positions = [single[]](0.0, 0.55, 1.0)
    $b.InterpolationColors = $cb
    return $b
}

function New-Text([string]$text, [single]$cx, [single]$cy, [single]$targetW) {
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $ff = New-Object System.Drawing.FontFamily "Segoe UI"
    $path.AddString($text, $ff, 1, 100.0, (New-Object System.Drawing.PointF 0, 0), [System.Drawing.StringFormat]::GenericTypographic)
    $b = $path.GetBounds()
    $sc = $targetW / $b.Width
    $m = New-Object System.Drawing.Drawing2D.Matrix
    $m.Translate($cx, $cy); $m.Scale($sc, $sc); $m.Translate(-($b.X + $b.Width / 2), -($b.Y + $b.Height / 2))
    $path.Transform($m)
    return $path
}

function New-IconBitmap([int]$s) {
    $bmp = New-Object System.Drawing.Bitmap $s, $s
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    $g.Clear([System.Drawing.Color]::Transparent)
    $sig = New-SignalBrush $s
    $white = [System.Drawing.Brushes]::White
    # one design for every size (taskbar, title bar, exe): solid signal tile with a bold white P
    $tile = New-RoundRect 0 0 $s $s ($s * 0.24)
    $g.FillPath($sig, $tile)
    $g.FillPath($white, (New-Text "P" ($s / 2) ($s / 2) ($s * 0.44)))
    $g.Dispose()
    return $bmp
}

$sizes = 16, 32, 48, 256
$pngs = @()
foreach ($s in $sizes) {
    $bmp = New-IconBitmap $s
    $ms = New-Object System.IO.MemoryStream
    $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
    $pngs += , $ms.ToArray()
    if ($s -eq 256) { $bmp.Save((Join-Path $root "assets\app-icon.png"), [System.Drawing.Imaging.ImageFormat]::Png) }
    $bmp.Dispose()
}
$fs = [System.IO.File]::Create($icoPath)
$bw = New-Object System.IO.BinaryWriter $fs
$bw.Write([uint16]0); $bw.Write([uint16]1); $bw.Write([uint16]$sizes.Count)
$offset = 6 + 16 * $sizes.Count
for ($i = 0; $i -lt $sizes.Count; $i++) {
    $s = $sizes[$i]; $dim = if ($s -ge 256) { 0 } else { $s }
    $bw.Write([byte]$dim); $bw.Write([byte]$dim); $bw.Write([byte]0); $bw.Write([byte]0)
    $bw.Write([uint16]1); $bw.Write([uint16]32)
    $bw.Write([uint32]$pngs[$i].Length); $bw.Write([uint32]$offset)
    $offset += $pngs[$i].Length
}
foreach ($p in $pngs) { $bw.Write($p) }
$bw.Close(); $fs.Close()

# --- compile
$dist = Join-Path $root "dist"
New-Item -ItemType Directory -Force $dist | Out-Null
$out = Join-Path $dist "PimActivator-$version.exe"
$res = @(
    "/resource:$root\src\MainWindow.xaml,MainWindow.xaml",
    "/resource:$root\docs\MANUAL.md,MANUAL.md",
    "/resource:$root\CHANGELOG.md,CHANGELOG.md",
    "/resource:$root\assets\logo.png,assets.logo.png",
    "/resource:$root\assets\logo-dark.png,assets.logo-dark.png",
    "/resource:$root\assets\app-icon.png,assets.app-icon.png",
    "/resource:$root\assets\app.ico,assets.app.ico"
)
$refs = @(
    "/r:$wpf\PresentationFramework.dll", "/r:$wpf\PresentationCore.dll", "/r:$wpf\WindowsBase.dll",
    "/r:System.Xaml.dll", "/r:System.Web.Extensions.dll", "/r:System.Core.dll", "/r:System.Net.Http.dll", "/r:System.Windows.Forms.dll", "/r:System.Drawing.dll"
)
& $csc /nologo /target:winexe /platform:anycpu /optimize+ /warn:4 "/out:$out" "/win32icon:$icoPath" @refs @res `
    "$root\src\App.cs" "$root\src\Workers.cs" "$root\src\GraphWorker.cs" "$root\src\NativeSplash.cs" $gen
if ($LASTEXITCODE -ne 0) { throw "Compilation failed" }

try { Copy-Item $out (Join-Path $dist "PimActivator.exe") -Force -ErrorAction Stop }
catch { Write-Warning "dist\PimActivator.exe is in use (close the app); use $out" }
Write-Host "Built $out"
