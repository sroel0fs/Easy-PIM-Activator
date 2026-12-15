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
# Draws the header/splash logo (signal-gradient "P" tile + "PIM Activator" wordmark).
# Writes logo.png (light theme, dark text) and logo-dark.png (dark theme, white text) into
# assets, linux\resources and macos\resources. Run on Windows; the PNGs are checked in. ASCII only.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Add-Type -AssemblyName System.Drawing
$W = 800; $H = 200

function New-RoundRect([single]$x, [single]$y, [single]$w, [single]$h, [single]$r) {
    $p = New-Object System.Drawing.Drawing2D.GraphicsPath
    $d = $r * 2
    $p.AddArc($x, $y, $d, $d, 180, 90); $p.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
    $p.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90); $p.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
    $p.CloseFigure()
    return $p
}

function New-Logo([bool]$dark, [string]$file) {
    $bmp = New-Object System.Drawing.Bitmap $W, $H
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.Clear([System.Drawing.Color]::Transparent)
    $c = [System.Drawing.Color]
    # tile
    $ts = 150.0; $tx = 4.0; $ty = 6.0
    $rect = New-Object System.Drawing.RectangleF $tx, $ty, $ts, $ts
    $br = New-Object System.Drawing.Drawing2D.LinearGradientBrush $rect, $c::FromArgb(210, 21, 35), $c::FromArgb(255, 46, 147), 45.0
    $cb = New-Object System.Drawing.Drawing2D.ColorBlend 3
    $cb.Colors = $c::FromArgb(210, 21, 35), $c::FromArgb(255, 59, 74), $c::FromArgb(255, 46, 147)
    $cb.Positions = [single[]](0.0, 0.55, 1.0)
    $br.InterpolationColors = $cb
    $g.FillPath($br, (New-RoundRect $tx $ty $ts $ts 36))
    # white P (path, centred on the tile)
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $ff = New-Object System.Drawing.FontFamily "Segoe UI"
    $path.AddString("P", $ff, 1, 100.0, (New-Object System.Drawing.PointF 0, 0), [System.Drawing.StringFormat]::GenericTypographic)
    $b = $path.GetBounds(); $sc = ($ts * 0.46) / $b.Width
    $m = New-Object System.Drawing.Drawing2D.Matrix
    $m.Translate($tx + $ts / 2, $ty + $ts / 2); $m.Scale($sc, $sc); $m.Translate(-($b.X + $b.Width / 2), -($b.Y + $b.Height / 2))
    $path.Transform($m)
    $g.FillPath([System.Drawing.Brushes]::White, $path)
    # wordmark
    $ink = if ($dark) { $c::White } else { $c::FromArgb(20, 20, 24) }
    
    $f1 = New-Object System.Drawing.Font "Segoe UI Semibold", 62, ([System.Drawing.FontStyle]::Regular), ([System.Drawing.GraphicsUnit]::Pixel)
    $g.DrawString("PIM Activator", $f1, (New-Object System.Drawing.SolidBrush $ink), 182, 52)
    $g.Dispose()
    foreach ($dir in "assets", "linux\resources", "macos\resources") {
        $bmp.Save((Join-Path $root (Join-Path $dir $file)), [System.Drawing.Imaging.ImageFormat]::Png)
    }
    $bmp.Dispose()
}
New-Logo $false "logo.png"
New-Logo $true "logo-dark.png"
Write-Host "Logos written."
