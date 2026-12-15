// PIM Activator - activate Microsoft Entra PIM roles.
// Copyright (C) 2026 PIM Activator contributors
// SPDX-License-Identifier: GPL-3.0-only
//
// This program is free software: you can redistribute it and/or modify it under
// the terms of the GNU General Public License version 3 as published by the Free
// Software Foundation.
//
// This program is distributed in the hope that it will be useful, but WITHOUT ANY
// WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
// PARTICULAR PURPOSE. See the GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License along with
// this program (see the LICENSE file). If not, see <https://www.gnu.org/licenses/>.
// PIM Activator - instant splash screen. ASCII only; C# 5.
//
// Why this is not WPF: loading WPF (PresentationFramework, XamlReader, fonts) is the slow part of starting the app, so a WPF
// splash can only appear when the app is nearly loaded. This one is a layered WinForms/GDI+ window on its own thread that is
// started as the very first thing in Main, before any WPF type is touched; the main thread loads the app in parallel.
// Keep this file free of WPF types, and do not call into MainController/Settings/Json from here (they pull in WPF and
// System.Web.Extensions): the theme is read straight from settings.json.
using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using Forms = System.Windows.Forms;

namespace PimActivator
{
    public static class NativeSplash
    {
        static SplashForm form;
        static volatile bool closeRequested;
        static volatile string status = "Starting...";

        public static void Start(bool demo)
        {
            var t = new Thread(delegate() { Run(demo); });
            t.SetApartmentState(ApartmentState.STA);
            t.IsBackground = true;
            t.Start();
        }

        public static void Status(string text) { status = text; }

        public static void Close()
        {
            closeRequested = true;
            var f = form;
            if (f != null && f.IsHandleCreated) { try { f.BeginInvoke(new Action(f.FadeOutAndClose)); } catch { } }
        }

        static void Run(bool demo)
        {
            try
            {
                form = new SplashForm(demo);
                Forms.Application.Run(form);
            }
            catch { }
        }

        sealed class SplashForm : Forms.Form
        {
            const int W = 460, H = 310, Pad = 24;           // size in 96-dpi units; Pad = room for the shadow
            readonly bool light, demo;
            readonly float scale;
            readonly Image logo;
            readonly Forms.Timer timer = new Forms.Timer { Interval = 25 };
            readonly System.Diagnostics.Stopwatch clock = System.Diagnostics.Stopwatch.StartNew();
            int fadeStart = -1;

            public SplashForm(bool demo)
            {
                this.demo = demo;
                light = ReadLight();
                using (var g = Graphics.FromHwnd(IntPtr.Zero)) scale = g.DpiX / 96f;
                logo = LoadLogo(light);

                FormBorderStyle = Forms.FormBorderStyle.None;
                ShowInTaskbar = false;
                TopMost = true;
                StartPosition = Forms.FormStartPosition.Manual;
                Size = new Size((int)Math.Ceiling(W * scale), (int)Math.Ceiling(H * scale));
                var area = Forms.Screen.PrimaryScreen.WorkingArea;
                Location = new Point(area.Left + (area.Width - Width) / 2, area.Top + (area.Height - Height) / 2);

                timer.Tick += delegate { Tick(); };
                Shown += delegate { timer.Start(); Render(255); if (closeRequested) FadeOutAndClose(); };
            }

            protected override bool ShowWithoutActivation { get { return true; } }

            protected override Forms.CreateParams CreateParams
            {
                get
                {
                    var cp = base.CreateParams;
                    cp.ExStyle |= 0x00080000 | 0x00000080 | 0x08000000;     // LAYERED | TOOLWINDOW | NOACTIVATE
                    return cp;
                }
            }

            static bool ReadLight()
            {
                try
                {
                    string p = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "PimActivator", "settings.json");
                    return File.Exists(p) && File.ReadAllText(p).Replace(" ", "").Contains("\"theme\":\"light\"");
                }
                catch { return false; }
            }

            static Image LoadLogo(bool light)
            {
                try
                {
                    using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(light ? "assets.logo.png" : "assets.logo-dark.png"))
                    using (var ms = new MemoryStream()) { s.CopyTo(ms); ms.Position = 0; return new Bitmap(ms); }
                }
                catch { return null; }
            }

            void Tick()
            {
                int alpha = 255;
                if (fadeStart >= 0)
                {
                    alpha = 255 - (int)((clock.ElapsedMilliseconds - fadeStart) * 255 / 180);
                    if (alpha <= 0) { timer.Stop(); Close(); Forms.Application.ExitThread(); return; }
                }
                Render((byte)alpha);
            }

            public void FadeOutAndClose() { if (fadeStart < 0) fadeStart = (int)clock.ElapsedMilliseconds; }

            static GraphicsPath Round(float x, float y, float w, float h, float r)
            {
                var p = new GraphicsPath(); float d = r * 2;
                p.AddArc(x, y, d, d, 180, 90); p.AddArc(x + w - d, y, d, d, 270, 90);
                p.AddArc(x + w - d, y + h - d, d, d, 0, 90); p.AddArc(x, y + h - d, d, d, 90, 90);
                p.CloseFigure();
                return p;
            }

            static Color C(string hex) { return ColorTranslator.FromHtml(hex); }

            void Render(byte alpha)
            {
                Color card = C(light ? "#FFFFFF" : "#363742"), line = C(light ? "#E6E6EC" : "#4C4D5B");
                Color ink = C(light ? "#0E0E12" : "#F5F5F9"), muted = C(light ? "#6A6A76" : "#A9AAB8");

                using (var bmp = new Bitmap(Width, Height, PixelFormat.Format32bppArgb))
                using (var g = Graphics.FromImage(bmp))
                {
                    g.SmoothingMode = SmoothingMode.AntiAlias;
                    g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAlias;
                    g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                    g.ScaleTransform(scale, scale);

                    float cx = Pad, cy = Pad, cw = W - 2 * Pad, ch = H - 2 * Pad;

                    // soft shadow
                    for (int i = 14; i >= 1; i--)
                        using (var sp = Round(cx - i, cy - i + 5, cw + 2 * i, ch + 2 * i, 18 + i))
                        using (var sb = new SolidBrush(Color.FromArgb(light ? 5 : 9, 0, 0, 0))) g.FillPath(sb, sp);

                    using (var cp = Round(cx, cy, cw, ch, 18))
                    {
                        using (var b = new SolidBrush(card)) g.FillPath(b, cp);
                        using (var pen = new Pen(line, 1f)) g.DrawPath(pen, cp);

                        // signal accent on the card's own outline: a 3px band clipped to the rounded shape
                        g.SetClip(cp);
                        using (var gb = new LinearGradientBrush(new RectangleF(cx, cy, cw, 3), C("#D21523"), C("#FF2E93"), 0f))
                        {
                            var blend = new ColorBlend(3);
                            blend.Colors = new[] { C("#D21523"), C("#FF3B4A"), C("#FF2E93") };
                            blend.Positions = new[] { 0f, 0.55f, 1f };
                            gb.InterpolationColors = blend;
                            g.FillRectangle(gb, cx, cy, cw, 3);
                        }
                        g.ResetClip();
                    }

                    // logo, title, status
                    if (logo != null)
                    {
                        float lh = 58, lw = lh * logo.Width / logo.Height;
                        g.DrawImage(logo, cx + (cw - lw) / 2, cy + 36, lw, lh);
                    }
                    var center = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center };
                    using (var f = new Font("Segoe UI", 15f, FontStyle.Bold, GraphicsUnit.Point))
                    using (var b = new SolidBrush(ink)) g.DrawString("PIM Activator", f, b, new RectangleF(cx, cy + 108, cw, 30), center);
                    using (var f = new Font("Segoe UI", 9f, FontStyle.Regular, GraphicsUnit.Point))
                    using (var b = new SolidBrush(muted)) g.DrawString(status, f, b, new RectangleF(cx, cy + 138, cw, 22), center);

                    // moving bar, clipped to its rounded track
                    float bw = 240, bx = cx + (cw - bw) / 2, by = cy + 172;
                    using (var track = Round(bx, by, bw, 4, 2))
                    {
                        using (var b = new SolidBrush(line)) g.FillPath(b, track);
                        double phase = (clock.ElapsedMilliseconds % 1250) / 1250.0;
                        float seg = 90, x = bx - seg + (float)(phase * (bw + seg));
                        g.SetClip(track);
                        using (var gb = new LinearGradientBrush(new RectangleF(x, by, seg, 4), C("#D21523"), C("#FF2E93"), 0f))
                            g.FillRectangle(gb, x, by, seg, 4);
                        g.ResetClip();
                    }

                    using (var f = new Font("Segoe UI", 8f, FontStyle.Regular, GraphicsUnit.Point))
                    using (var b = new SolidBrush(muted))
                        g.DrawString("v" + AppInfo.Version + (demo ? " (demo)" : ""), f, b, new RectangleF(cx, cy + 190, cw, 20), center);

                    Present(bmp, alpha);
                }
            }

            // per-pixel alpha window: hand the ARGB bitmap to the window manager
            void Present(Bitmap bmp, byte alpha)
            {
                IntPtr screenDc = GetDC(IntPtr.Zero), memDc = CreateCompatibleDC(screenDc), hBmp = IntPtr.Zero, old = IntPtr.Zero;
                try
                {
                    hBmp = bmp.GetHbitmap(Color.FromArgb(0));
                    old = SelectObject(memDc, hBmp);
                    Point pos = new Point(Left, Top), src = Point.Empty;
                    Size size = new Size(bmp.Width, bmp.Height);
                    var blend = new BLENDFUNCTION { BlendOp = 0, BlendFlags = 0, SourceConstantAlpha = alpha, AlphaFormat = 1 };
                    UpdateLayeredWindow(Handle, screenDc, ref pos, ref size, memDc, ref src, 0, ref blend, 2);
                }
                finally
                {
                    if (old != IntPtr.Zero) SelectObject(memDc, old);
                    if (hBmp != IntPtr.Zero) DeleteObject(hBmp);
                    DeleteDC(memDc);
                    ReleaseDC(IntPtr.Zero, screenDc);
                }
            }

            [StructLayout(LayoutKind.Sequential)]
            struct BLENDFUNCTION { public byte BlendOp, BlendFlags, SourceConstantAlpha, AlphaFormat; }

            [DllImport("user32.dll", SetLastError = true)]
            static extern bool UpdateLayeredWindow(IntPtr hwnd, IntPtr hdcDst, ref Point pptDst, ref Size psize, IntPtr hdcSrc, ref Point pprSrc, int crKey, ref BLENDFUNCTION pblend, int dwFlags);
            [DllImport("user32.dll")] static extern IntPtr GetDC(IntPtr hwnd);
            [DllImport("user32.dll")] static extern int ReleaseDC(IntPtr hwnd, IntPtr hdc);
            [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr hdc);
            [DllImport("gdi32.dll")] static extern bool DeleteDC(IntPtr hdc);
            [DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr hdc, IntPtr obj);
            [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr obj);
        }
    }
}
