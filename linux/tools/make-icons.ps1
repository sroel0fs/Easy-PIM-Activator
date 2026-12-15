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
# Writes the Linux icon set (white "P" on the signal-gradient tile) into linux\resources\icons. Run on Windows. ASCII only.
# Same drawing as the Windows icon in ..\..\build.ps1; the PNGs are checked in, so this only has to run when the icon changes.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$out = Join-Path $root "resources\icons"
New-Item -ItemType Directory -Force $out | Out-Null
Add-Type -AssemblyName System.Drawing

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
    $g.FillPath((New-SignalBrush $s), (New-RoundRect 0 0 $s $s ($s * 0.24)))
    $g.FillPath([System.Drawing.Brushes]::White, (New-Text "P" ($s / 2) ($s / 2) ($s * 0.44)))
    $g.Dispose()
    return $bmp
}

foreach ($s in 16, 22, 24, 32, 48, 64, 128, 256, 512) {
    $bmp = New-IconBitmap $s
    $bmp.Save((Join-Path $out ("pim-activator-{0}.png" -f $s)), [System.Drawing.Imaging.ImageFormat]::Png)
    if ($s -eq 256) { $bmp.Save((Join-Path $root "resources\app-icon.png"), [System.Drawing.Imaging.ImageFormat]::Png) }
    $bmp.Dispose()
}
Write-Host "Icons written to $out"
