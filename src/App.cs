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
// PIM Activator - WPF front end. ASCII only; C# 5.
using System;
using System.Collections.Generic;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Data;
using System.Windows.Markup;
using Shapes = System.Windows.Shapes;
using Forms = System.Windows.Forms;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Windows.Threading;

namespace PimActivator
{
    // ---------------------------------------------------------------- settings
    public sealed class Settings
    {
        public string Theme = "dark";
        public int DurationHours = 4;
        public string Justification = "Admin work";
        public string TicketSystem = "Ticketsystem";
        public string DefaultTicketNumber = "12345";
        public bool CloseBrowserAfterSignIn = true;
        public bool AutoRenew = false;
        public int ExcludedDurationHours = 2;   // roles in ExcludeFromAll (SecurityAdministrator) are limited to this by their PIM policy
        public string WorkStart = "07:30", WorkEnd = "16:30";
        public string AutoRenewDay = "";    // the day the auto-renew switch was turned on: it is only valid that day
        public string AutoRenewOffDay = ""; // the day the user switched it off by hand: it does not switch itself on again that day
        public bool MuteNotifications = false;   // no tray balloons; messages still show in the window

        // "now" for the working-hours logic. Test hook: PIM_FAKE_NOW=14:30 pretends it is that time of day (today's date).
        public static DateTime Now()
        {
            TimeSpan t;
            return TimeSpan.TryParse(Environment.GetEnvironmentVariable("PIM_FAKE_NOW") ?? "", CultureInfo.InvariantCulture, out t) ? DateTime.Today + t : DateTime.Now;
        }
        public static string Today() { return Now().ToString("yyyy-MM-dd", CultureInfo.InvariantCulture); }

        static TimeSpan ParseTime(string s, TimeSpan def)
        {
            TimeSpan t;
            return TimeSpan.TryParse(s ?? "", CultureInfo.InvariantCulture, out t) && t >= TimeSpan.Zero && t < TimeSpan.FromHours(24) ? t : def;
        }
        public TimeSpan WorkStartTime { get { return ParseTime(WorkStart, new TimeSpan(7, 30, 0)); } }
        public TimeSpan WorkEndTime { get { return ParseTime(WorkEnd, new TimeSpan(16, 30, 0)); } }
        // inside the working day: from the start up to (not including) the end. Only automatic renewal is tied to this.
        public bool InWorkHours(DateTime t) { return t.TimeOfDay >= WorkStartTime && t.TimeOfDay < WorkEndTime; }
        public List<string> ExcludeFromAll = new List<string> { "SecurityAdministrator*" };

        public static string Dir
        {
            get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "PimActivator"); }
        }
        static string FilePath { get { return Path.Combine(Dir, "settings.json"); } }

        public static Settings Load()
        {
            var s = new Settings();
            try
            {
                if (!File.Exists(FilePath)) return s;
                var d = Json.Dict(Json.Read(File.ReadAllText(FilePath, Encoding.UTF8)));
                if (d == null) return s;
                if (d.ContainsKey("theme")) s.Theme = Json.Get(d, "theme") == "light" ? "light" : "dark";
                int h; if (int.TryParse(Json.Get(d, "durationHours"), out h) && h > 0 && h <= 24) s.DurationHours = h;
                if (d.ContainsKey("justification")) s.Justification = Json.Get(d, "justification");
                if (Json.Get(d, "ticketSystem").Length > 0) s.TicketSystem = Json.Get(d, "ticketSystem");   // an empty value (older versions) keeps the default
                if (d.ContainsKey("defaultTicketNumber")) s.DefaultTicketNumber = Json.Get(d, "defaultTicketNumber");
                if (d.ContainsKey("closeBrowserAfterSignIn")) s.CloseBrowserAfterSignIn = Json.Get(d, "closeBrowserAfterSignIn") != "False";
                if (d.ContainsKey("autoRenew")) s.AutoRenew = Json.Get(d, "autoRenew") == "True";
                int edh; if (int.TryParse(Json.Get(d, "excludedDurationHours"), out edh) && edh >= 1 && edh <= 24) s.ExcludedDurationHours = edh;
                // Older versions saved their default hours (08:00 - 16:00) in this file. Hours are only read when this file was
                // written with the current defaults in mind (workHoursVersion 2); otherwise the new defaults (07:30 - 16:30) apply.
                if (Json.Get(d, "workHoursVersion") == "2")
                {
                    if (d.ContainsKey("workStart")) s.WorkStart = Json.Get(d, "workStart");
                    if (d.ContainsKey("workEnd")) s.WorkEnd = Json.Get(d, "workEnd");
                }
                // normalise to HH:mm; an end that is not after the start falls back to the defaults
                TimeSpan ws = s.WorkStartTime, we = s.WorkEndTime;
                if (we <= ws) { ws = new TimeSpan(7, 30, 0); we = new TimeSpan(16, 30, 0); }
                s.WorkStart = ws.ToString(@"hh\:mm"); s.WorkEnd = we.ToString(@"hh\:mm");
                // the auto-renew switch is for one working day: off on another day, and off outside working hours
                s.AutoRenewDay = Json.Get(d, "autoRenewDay");
                s.AutoRenewOffDay = Json.Get(d, "autoRenewOffDay");
                if (d.ContainsKey("muteNotifications")) s.MuteNotifications = Json.Get(d, "muteNotifications") == "True";
                if (s.AutoRenew && (s.AutoRenewDay != Today() || !s.InWorkHours(Now()))) s.AutoRenew = false;
                if (d.ContainsKey("excludeFromAll"))
                    s.ExcludeFromAll = Json.List(d["excludeFromAll"]).Select(x => Json.Str(x)).Where(x => x.Length > 0).ToList();
            }
            catch { }
            return s;
        }

        public void Save()
        {
            try
            {
                Directory.CreateDirectory(Dir);
                var d = new Dictionary<string, object>
                {
                    { "theme", Theme }, { "durationHours", DurationHours }, { "justification", Justification },
                    { "ticketSystem", TicketSystem }, { "defaultTicketNumber", DefaultTicketNumber }, { "closeBrowserAfterSignIn", CloseBrowserAfterSignIn },
                    { "autoRenew", AutoRenew }, { "excludedDurationHours", ExcludedDurationHours }, { "workStart", WorkStart }, { "workEnd", WorkEnd }, { "workHoursVersion", 2 }, { "autoRenewDay", AutoRenewDay }, { "autoRenewOffDay", AutoRenewOffDay }, { "muteNotifications", MuteNotifications }, { "excludeFromAll", ExcludeFromAll }
                };
                File.WriteAllText(FilePath, Json.Write(d), new UTF8Encoding(false));
            }
            catch { }
        }

        public bool IsExcluded(string roleName)
        {
            foreach (string pat in ExcludeFromAll)
            {
                string rx = "^" + Regex.Escape(pat).Replace("\\*", ".*").Replace("\\?", ".") + "$";
                if (Regex.IsMatch(roleName, rx, RegexOptions.IgnoreCase)) return true;
            }
            return false;
        }
    }

    // ---------------------------------------------------------------- list item
    public sealed class RoleItem : INotifyPropertyChanged
    {
        public event PropertyChangedEventHandler PropertyChanged;
        public int Index;
        public string Name { get; set; }
        public string PimType;
        public DateTime? ExpiresAt;
        public bool Excluded;
        bool isActive;
        bool selected;
        public Func<string, Brush> Brushes;

        public string TypeLabel { get { return PimType == "Group" ? "Group" : "Directory"; } }
        public bool IsActive { get { return isActive; } set { isActive = value; Raise("IsActive"); Raise("CanSelect"); Raise("StatusText"); Raise("TimeText"); Raise("Tip"); Raise("DotBrush"); } }
        public bool CanSelect { get { return !isActive; } }
        public bool Selected
        {
            get { return selected && !isActive; }
            set { if (selected == value) return; selected = value; Raise("Selected"); }
        }

        public string StatusText
        {
            get
            {
                if (!isActive) return "Eligible";
                if (!ExpiresAt.HasValue) return "Active";
                TimeSpan left = ExpiresAt.Value - DateTime.Now;
                if (left.TotalMinutes < 1) return "Expiring";
                return "Active - " + (left.TotalHours >= 1 ? ((int)left.TotalHours) + "h " + left.Minutes + "m" : left.Minutes + "m");
            }
        }
        // chip: amber dot = eligible, green dot = active (with the time left)
        public Brush DotBrush { get { return Brushes(isActive ? "GreenInk" : "AmberInk"); } }
        public string TimeText
        {
            get
            {
                if (!isActive || !ExpiresAt.HasValue) return "";
                TimeSpan left = ExpiresAt.Value - DateTime.Now;
                if (left.TotalMinutes < 1) return "expiring";
                return left.TotalHours >= 1 ? ((int)left.TotalHours) + "h " + left.Minutes + "m" : left.Minutes + "m";
            }
        }
        public string Tip { get { return Name + " (" + TypeLabel + ") - " + StatusText; } }

        public void Tick()
        {
            if (isActive && ExpiresAt.HasValue && ExpiresAt.Value <= DateTime.Now) { ExpiresAt = null; IsActive = false; }
            else { Raise("StatusText"); Raise("TimeText"); Raise("Tip"); }
        }
        public void RefreshBrushes() { Raise("DotBrush"); }
        void Raise(string p) { var h = PropertyChanged; if (h != null) h(this, new PropertyChangedEventArgs(p)); }
    }

    // ---------------------------------------------------------------- entry point
    public static class Program
    {
        [System.Runtime.InteropServices.DllImport("user32.dll")]
        static extern bool SetProcessDPIAware();

        // Main must stay tiny and must not mention any WPF type: the JIT loads the types a method uses when it compiles it,
        // and loading WPF is the slow part of the start. So: show the splash first (own thread, no WPF), then call Run.
        [STAThread]
        public static int Main(string[] args)
        {
            // --demo: fake data, no sign-in. --demo-soon: same, but one role is about to expire (to see the reminder).
            bool soon = args.Any(a => a.Equals("--demo-soon", StringComparison.OrdinalIgnoreCase));
            bool demo = soon || args.Any(a => a.Equals("--demo", StringComparison.OrdinalIgnoreCase));
            try { SetProcessDPIAware(); } catch { }          // same DPI mode WPF uses, so the splash is sharp on scaled displays
            NativeSplash.Start(demo);
            return Run(demo, soon);
        }

        [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
        static int Run(bool demo, bool soon)
        {
            var app = new Application { ShutdownMode = ShutdownMode.OnMainWindowClose };
            app.DispatcherUnhandledException += delegate(object s, DispatcherUnhandledExceptionEventArgs e)
            {
                MessageBox.Show(e.Exception.Message, "PIM Activator", MessageBoxButton.OK, MessageBoxImage.Error);
                e.Handled = true;
            };

            MainController ctl;
            try
            {
                NativeSplash.Status("Loading the interface...");
                ctl = new MainController(demo, soon);
            }
            catch (Exception ex)
            {
                NativeSplash.Close();
                MessageBox.Show(ex.Message, "PIM Activator", MessageBoxButton.OK, MessageBoxImage.Error);
                return 1;
            }
            NativeSplash.Status("Opening...");
            int hold;                                       // test hook: PIM_SPLASH_HOLD_MS keeps the splash up longer
            int.TryParse(Environment.GetEnvironmentVariable("PIM_SPLASH_HOLD_MS"), out hold);
            ctl.Window.ContentRendered += delegate
            {
                if (hold <= 0) { NativeSplash.Close(); ctl.BringToFront(); return; }
                var t = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(hold) };
                t.Tick += delegate { t.Stop(); NativeSplash.Close(); ctl.BringToFront(); };
                t.Start();
            };
            app.MainWindow = ctl.Window;
            return app.Run(ctl.Window);
        }
    }

    // ---------------------------------------------------------------- main window logic
    public sealed class MainController
    {
        public readonly Window Window;
        readonly bool demo;
        readonly Settings settings = Settings.Load();
        readonly ObservableCollection<RoleItem> items = new ObservableCollection<RoleItem>();
        ICollectionView dirView, groupView;
        readonly DispatcherTimer timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(15) };
        IWorker worker;
        bool connected;
        bool busy;
        string pillKind = "Amber";
        bool light;
        readonly StringBuilder log = new StringBuilder();

        // palette: key -> {dark, light}
        static readonly Dictionary<string, string[]> Palette = new Dictionary<string, string[]>
        {
            { "BgBrush",    new[] { "#2B2C34", "#F5F5F9" } },
            { "CardBrush",  new[] { "#363742", "#FFFFFF" } },
            { "LineBrush",  new[] { "#4C4D5B", "#E6E6EC" } },
            { "InkBrush",   new[] { "#F5F5F9", "#0E0E12" } },
            { "MutedBrush", new[] { "#A9AAB8", "#6A6A76" } },
            { "AccentBrush",new[] { "#FF3B4A", "#D21523" } },
            { "GreenTint",  new[] { "#1F4030", "#DDF6E6" } },
            { "GreenInk",   new[] { "#7BE0A4", "#1B7A43" } },
            { "BlueTint",   new[] { "#243A60", "#E1ECFF" } },
            { "BlueInk",    new[] { "#8FB6FF", "#2456B8" } },
            { "AmberTint",  new[] { "#4D3E18", "#FFF0C7" } },
            { "AmberInk",   new[] { "#FFD36B", "#8A5A00" } },
            { "RedTint",    new[] { "#52262F", "#FFE1E5" } },
            { "RedInk",     new[] { "#FF8A95", "#B3202F" } }
        };

        // named elements
        readonly Image logo;
        readonly TextBlock accountText, statusTitle, countText, emptyText, messageText, versionText, dirHeader, groupHeader, errorText, logText;
        readonly Shapes.Ellipse statusDot;
        readonly System.Windows.Controls.Primitives.ToggleButton autoSwitch;
        bool autoRenew;
        readonly StackPanel loadingPanel, signInPanel, listTools;
        readonly TextBlock loadingTitle, loadingText;
        readonly Border errorBanner;
        readonly Button themeDark, themeLight, helpButton, changelogButton, selectAllButton, clearButton, refreshButton, activateSelected, activateAll, activateExcluded, signInButton, msgToggle;
        readonly TextBox searchBox, justificationBox, ticketBox, ticketSystemBox;
        readonly ComboBox durationBox;
        readonly ItemsControl dirList, groupList;
        readonly ScrollViewer msgBody;
        readonly Shapes.Path msgArrow;
        readonly ProgressBar busyBar;
        string pillText = "";

        internal static Stream Res(string name) { return Assembly.GetExecutingAssembly().GetManifestResourceStream(name); }
        static string ResText(string name)
        {
            using (var s = Res(name)) { if (s == null) return ""; using (var r = new StreamReader(s, Encoding.UTF8)) return r.ReadToEnd(); }
        }
        internal static BitmapImage Img(string name)
        {
            var bi = new BitmapImage();
            bi.BeginInit();
            bi.StreamSource = Res(name);
            bi.CacheOption = BitmapCacheOption.OnLoad;
            bi.EndInit();
            bi.Freeze();
            return bi;
        }

        readonly bool demoSoon;

        public MainController(bool demo, bool demoSoon)
        {
            this.demo = demo;
            this.demoSoon = demoSoon;
            using (var xs = Res("MainWindow.xaml")) Window = (Window)XamlReader.Load(xs);
            try { Window.Icon = Img("assets.app-icon.png"); } catch { }

            Func<string, object> f = Window.FindName;
            logo = (Image)f("LogoImage");
            accountText = (TextBlock)f("AccountText");
            statusTitle = (TextBlock)f("StatusTitle");
            statusDot = (Shapes.Ellipse)f("StatusDot");
            dirHeader = (TextBlock)f("DirHeader");
            groupHeader = (TextBlock)f("GroupHeader");
            errorBanner = (Border)f("ErrorBanner");
            errorText = (TextBlock)f("ErrorText");
            logText = (TextBlock)f("LogText");
            msgToggle = (Button)f("MessagesToggle");
            msgBody = (ScrollViewer)f("MessagesBody");
            msgArrow = (Shapes.Path)f("MessagesArrow");
            countText = (TextBlock)f("CountText");
            emptyText = (TextBlock)f("EmptyText");
            loadingPanel = (StackPanel)f("LoadingPanel");
            loadingTitle = (TextBlock)f("LoadingTitle");
            loadingText = (TextBlock)f("LoadingText");
            messageText = (TextBlock)f("MessageText");
            activateExcluded = (Button)f("ActivateExcludedButton");
            signInButton = (Button)f("SignInButton");
            signInPanel = (StackPanel)f("SignInPanel");
            listTools = (StackPanel)f("ListTools");
            autoSwitch = (System.Windows.Controls.Primitives.ToggleButton)f("AutoRenewSwitch");
            var autoLabel = (TextBlock)f("AutoRenewLabel");
            var autoHint = (TextBlock)f("AutoRenewHint");
            Action refreshAutoText = delegate
            {
                autoLabel.Text = "Re-activate automatically, " + settings.WorkStart + " - " + settings.WorkEnd;
                autoHint.Text = "Switches itself on at " + settings.WorkStart + ". Activates roles again after they expire, for the Duration or fewer hours so it ends around " + settings.WorkEnd +
                    ". Switches itself off at " + settings.WorkEnd + ".";
            };
            refreshAutoText();
            var workStartBox = (TextBox)f("WorkStartBox");
            var workEndBox = (TextBox)f("WorkEndBox");
            workStartBox.Text = settings.WorkStart; workEndBox.Text = settings.WorkEnd;
            Action applyWorkHours = delegate
            {
                TimeSpan ws, we;
                string[] fmts = new string[] { "h\\:mm", "hh\\:mm" };
                bool ok = TimeSpan.TryParseExact(workStartBox.Text.Trim(), fmts, CultureInfo.InvariantCulture, out ws);
                if (!TimeSpan.TryParseExact(workEndBox.Text.Trim(), fmts, CultureInfo.InvariantCulture, out we)) ok = false;
                if (ok) ok = ws.TotalHours < 24 && we.TotalHours < 24 && we > ws;
                if (!ok)
                {
                    workStartBox.Text = settings.WorkStart; workEndBox.Text = settings.WorkEnd;
                    SetMessage("Working hours must look like 07:30 and 16:30, and the end must be after the start.", "warn");
                    return;
                }
                string a = ws.ToString("hh\\:mm"), b = we.ToString("hh\\:mm");
                workStartBox.Text = a; workEndBox.Text = b;
                if (a == settings.WorkStart && b == settings.WorkEnd) return;
                settings.WorkStart = a; settings.WorkEnd = b; settings.Save();
                refreshAutoText();
                SetMessage("Working hours for automatic renewal are now " + a + " - " + b + ".", "info");
            };
            foreach (var wb in new TextBox[] { workStartBox, workEndBox })
            {
                wb.LostFocus += delegate { applyWorkHours(); };
                wb.KeyDown += delegate(object sender, System.Windows.Input.KeyEventArgs e) { if (e.Key == System.Windows.Input.Key.Enter) { System.Windows.Input.Keyboard.ClearFocus(); applyWorkHours(); } };
            }
            var muteSwitch = (System.Windows.Controls.Primitives.ToggleButton)f("MuteSwitch");
            ((TextBlock)f("MuteLabel")).Text = "Mute notifications";
            ((TextBlock)f("MuteHint")).Text = "No pop-ups from the tray. Messages still show in the window.";
            muteSwitch.IsChecked = settings.MuteNotifications;
            muteSwitch.Click += delegate
            {
                settings.MuteNotifications = muteSwitch.IsChecked == true; settings.Save();
                SetMessage(settings.MuteNotifications ? "Notifications are muted. Messages still show here." : "Notifications are on.", "info");
            };
            autoRenew = settings.AutoRenew;
            autoSwitch.IsChecked = autoRenew;
            autoSwitch.Click += delegate
            {
                bool on = autoSwitch.IsChecked == true;
                if (on && RenewWindow(ClockNow()) != "ok")
                {
                    autoSwitch.IsChecked = false;
                    SetMessage("Automatic renewal only works during working hours (" + settings.WorkStart + " - " + settings.WorkEnd + ") and switches itself off at " + settings.WorkEnd + ". You can still activate roles by hand.", "warn");
                    return;
                }
                autoRenew = on;
                settings.AutoRenew = on; settings.AutoRenewDay = on ? Settings.Today() : "";
                settings.AutoRenewOffDay = on ? "" : Settings.Today();       // switched off by hand: not switched on again today
                settings.Save();
                if (!on) renewPending.Clear();
                SetMessage(on ? "Automatic renewal is on until " + settings.WorkEnd + ": roles that are active now are activated again after they have expired, for as many hours as are left in the working day."
                              : "Automatic renewal is off.", "info");
            };
            versionText = (TextBlock)f("VersionText");
            themeDark = (Button)f("ThemeDarkButton");
            themeLight = (Button)f("ThemeLightButton");
            helpButton = (Button)f("HelpButton");
            changelogButton = (Button)f("ChangelogButton");
            selectAllButton = (Button)f("SelectAllButton");
            clearButton = (Button)f("ClearButton");
            refreshButton = (Button)f("RefreshButton");
            activateSelected = (Button)f("ActivateSelectedButton");
            activateAll = (Button)f("ActivateAllButton");
            searchBox = (TextBox)f("SearchBox");
            justificationBox = (TextBox)f("JustificationBox");
            ticketBox = (TextBox)f("TicketBox");
            ticketSystemBox = (TextBox)f("TicketSystemBox");
            durationBox = (ComboBox)f("DurationBox");
            dirList = (ItemsControl)f("DirList");
            groupList = (ItemsControl)f("GroupList");
            busyBar = (ProgressBar)f("BusyBar");

            versionText.Text = "v" + AppInfo.Version + (demo ? " (demo)" : "");
            Window.Title = "PIM Activator " + AppInfo.Version + (demo ? " (demo)" : "");

            foreach (int h in new[] { 1, 2, 4, 8 })
                durationBox.Items.Add(new ComboBoxItem { Content = h + (h == 1 ? " hour" : " hours"), Tag = h });
            int pick = durationBox.Items.Cast<ComboBoxItem>().ToList().FindIndex(i => (int)i.Tag == settings.DurationHours);
            durationBox.SelectedIndex = pick >= 0 ? pick : 2;
            justificationBox.Text = settings.Justification;
            ticketSystemBox.Text = settings.TicketSystem;
            ticketBox.Text = settings.DefaultTicketNumber;

            // two views over the same list: directory roles and PIM groups, both honour the filter box
            dirView = new CollectionViewSource { Source = items }.View;
            groupView = new CollectionViewSource { Source = items }.View;
            dirView.Filter = delegate(object o) { return ((RoleItem)o).PimType != "Group" && Matches((RoleItem)o); };
            groupView.Filter = delegate(object o) { return ((RoleItem)o).PimType == "Group" && Matches((RoleItem)o); };
            dirList.ItemsSource = dirView;
            groupList.ItemsSource = groupView;

            searchBox.TextChanged += delegate { dirView.Refresh(); groupView.Refresh(); UpdateState(); };
            themeDark.Click += delegate { SetTheme(false); };
            themeLight.Click += delegate { SetTheme(true); };
            msgToggle.Click += delegate
            {
                bool open = msgBody.Visibility != Visibility.Visible;
                msgBody.Visibility = open ? Visibility.Visible : Visibility.Collapsed;
                ((RotateTransform)msgArrow.RenderTransform).Angle = open ? 90 : 0;
            };
            Window.SourceInitialized += delegate { ApplyChrome(Window); };

            // The Messages card is rounded (radius 12, 1px border): clip its content to the inner curve (11)
            // so the busy bar along its top edge follows the corners instead of sticking out.
            var msgInner = (FrameworkElement)f("MessagesInner");
            msgInner.SizeChanged += delegate
            {
                msgInner.Clip = new RectangleGeometry(new Rect(0, 0, msgInner.ActualWidth, msgInner.ActualHeight), 11, 11);
            };
            helpButton.Click += delegate { ShowText("Manual", ResText("MANUAL.md")); };
            changelogButton.Click += delegate { ShowText("Changelog", ResText("CHANGELOG.md")); };
            selectAllButton.Click += delegate { foreach (RoleItem r in items) r.Selected = r.CanSelect && !r.Excluded; };
            clearButton.Click += delegate { foreach (RoleItem r in items) r.Selected = false; };
            refreshButton.Click += async delegate { await (connected ? LoadRoles() : Connect()); };
            activateSelected.Click += async delegate { await Activate(items.Where(r => r.Selected).ToList(), false); };
            activateAll.Click += async delegate { await Activate(items.Where(r => r.CanSelect && !r.Excluded).ToList(), true); };

            timer.Tick += delegate { foreach (RoleItem r in items) r.Tick(); CheckExpiryReminder(); UpdateState(); };
            timer.Start();

            // minimize -> system tray; close -> ask: keep in tray or close the app
            InitTray();
            Window.StateChanged += delegate { if (Window.WindowState == WindowState.Minimized) HideToTray(true); };
            Application.Current.SessionEnding += delegate { exiting = true; };      // never block a Windows logoff/shutdown
            Window.Closed += delegate { if (tray != null) { tray.Visible = false; tray.Dispose(); } };
            Window.Closing += delegate(object s, CancelEventArgs e)
            {
                if (!exiting)
                {
                    string choice = AskCloseAction();
                    if (choice == "tray") { e.Cancel = true; HideToTray(true); return; }
                    if (choice == null) { e.Cancel = true; return; }
                    exiting = true;
                }
                settings.Justification = justificationBox.Text;
                settings.TicketSystem = ticketSystemBox.Text;
                settings.DurationHours = SelectedHours();
                settings.Save();
                if (worker != null) worker.Dispose();
            };
            // no automatic sign-in: the browser only opens when the user presses "Sign in"
            signInButton.Click += async delegate { await Connect(); };
            activateExcluded.Click += async delegate { await Activate(items.Where(r => r.Excluded && r.CanSelect).ToList(), false); };

            light = settings.Theme == "light";
            ApplyTheme();
            SetPill("Amber", "Not signed in");
            accountText.Text = "Press Sign in to connect";
            SetMessage("Press Sign in to connect.", "info");
            UpdateState();
        }

        // ------------------------------------------------------------ bring to front
        // Window.Activate() alone is often refused (Windows' foreground lock): the splash window never takes the
        // foreground (it is a no-activate window), so by the time the real window opens another program still owns it
        // and ours would open behind it. Attaching to the foreground thread's input queue lifts the lock for the call.
        [System.Runtime.InteropServices.DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
        [System.Runtime.InteropServices.DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
        [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool AttachThreadInput(uint idAttach, uint idAttachTo, bool attach);
        [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
        [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool BringWindowToTop(IntPtr h);
        [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
        [System.Runtime.InteropServices.DllImport("kernel32.dll")] static extern uint GetCurrentThreadId();

        public void BringToFront()
        {
            try
            {
                if (Window.WindowState == WindowState.Minimized) Window.WindowState = WindowState.Normal;
                IntPtr hwnd = new System.Windows.Interop.WindowInteropHelper(Window).Handle;
                IntPtr fg = GetForegroundWindow();
                uint pid, fgThread = fg == IntPtr.Zero ? 0 : GetWindowThreadProcessId(fg, out pid);
                uint cur = GetCurrentThreadId();
                bool attached = fgThread != 0 && fgThread != cur && AttachThreadInput(cur, fgThread, true);
                try { ShowWindow(hwnd, 5); BringWindowToTop(hwnd); SetForegroundWindow(hwnd); }
                finally { if (attached) AttachThreadInput(cur, fgThread, false); }
                Window.Topmost = true; Window.Topmost = false;      // z-order nudge in case the foreground call was still refused
                Window.Activate();
                Window.Focus();
            }
            catch { }
        }

        // ------------------------------------------------------------ system tray
        Forms.NotifyIcon tray;
        bool exiting;

        void InitTray()
        {
            tray = new Forms.NotifyIcon { Text = "PIM Activator", Visible = false };
            try { using (var s = Res("assets.app.ico")) tray.Icon = new System.Drawing.Icon(s, Forms.SystemInformation.SmallIconSize); }
            catch { tray.Icon = System.Drawing.SystemIcons.Application; }
            var menu = new Forms.ContextMenuStrip();
            menu.Items.Add("Open PIM Activator", null, delegate { RestoreFromTray(); });
            menu.Items.Add(new Forms.ToolStripSeparator());
            menu.Items.Add("Exit", null, delegate { exiting = true; Window.Close(); });
            tray.ContextMenuStrip = menu;
            tray.MouseClick += delegate(object s, Forms.MouseEventArgs e) { if (e.Button == Forms.MouseButtons.Left) RestoreFromTray(); };
            tray.BalloonTipClicked += delegate { RestoreFromTray(); };
        }

        // balloon next to the tray: the icon has to exist while it is shown
        void Balloon(string text, Forms.ToolTipIcon icon)
        {
            bool wasShown = tray.Visible;
            tray.Visible = true;
            tray.ShowBalloonTip(10000, "PIM Activator", text + " Click to open the app.", icon);
            if (!wasShown)
            {
                var t = new DispatcherTimer { Interval = TimeSpan.FromSeconds(12) };
                t.Tick += delegate { t.Stop(); if (Window.IsVisible) tray.Visible = false; };
                t.Start();
            }
        }

        // notice in the window + balloon
        void Notify(string text, string kind)
        {
            SetMessage(text, kind);
            if (settings.MuteNotifications) return;                       // muted: the message still shows in the window
            Balloon(text.Split('\n')[0], kind == "ok" ? Forms.ToolTipIcon.Info : Forms.ToolTipIcon.Warning);
        }

        // ---- automatic renewal ----------------------------------------------------------------------
        // Test hook: PIM_FAKE_NOW=14:30 makes the working-hours logic think it is that time of day (see Settings.Now).
        static DateTime ClockNow() { return Settings.Now(); }

        // "ok" = inside working hours, "outside" = before the start or from the end of the working day
        string RenewWindow(DateTime clock)
        {
            return settings.InWorkHours(clock) ? "ok" : "outside";
        }

        // How long an automatic renewal lasts: the Duration box, but no more than the hours left in the working day, counted
        // up to the next whole hour, so it ends around the end of the day. With the end at 16:30: 12:30-13:29 -> 4 h,
        // 13:30-14:29 -> 3 h, 14:30-15:29 -> 2 h, 15:30-16:29 -> 1 h (with the end at 16:00 these were 14:00-14:59 -> 2 h and
        // 15:00-15:59 -> 1 h). The excluded role (SecurityAdministrator) also keeps its own maximum.
        int AutoHours(bool excluded)
        {
            int minutesLeft = (int)(settings.WorkEndTime.TotalMinutes - Math.Floor(ClockNow().TimeOfDay.TotalMinutes));
            int left = Math.Max(1, (minutesLeft + 59) / 60);
            int h = Math.Min(SelectedHours(), left);
            return excluded ? Math.Min(h, settings.ExcludedDurationHours) : h;
        }

        // From the start of the working day the switch turns itself on (unless the user switched it off by hand today).
        void AutoRenewOn()
        {
            autoRenew = true; autoSwitch.IsChecked = true;
            settings.AutoRenew = true; settings.AutoRenewDay = Settings.Today(); settings.Save();
            Notify("Automatic re-activation is on until " + settings.WorkEnd + ": roles that are active now are activated again after they have expired. Switch it off if you do not want that today.", "ok");
        }

        // The switch is for one working day: at the end of the day (or on a new day) it turns itself off.
        void AutoRenewOff(string extra)
        {
            if (!autoRenew) return;
            autoRenew = false; autoSwitch.IsChecked = false;
            settings.AutoRenew = false; settings.Save();
            renewPending.Clear();
            Notify("Working hours are over (" + settings.WorkEnd + "): automatic renewal is switched off. Roles that expire now are not renewed; switch it on again tomorrow. You can still activate roles by hand." + extra, "warn");
        }

        // Run from the 15 s timer. With auto-renew off: one general reminder when the first active role is within 5 minutes of
        // expiring (not one per role); it re-arms once no active role is in that window any more. With auto-renew on: renew
        // nothing (the roles are re-activated after they expire, never extended).
        bool reminded;
        readonly HashSet<string> renewPending = new HashSet<string>();     // roles to re-activate once they have expired
        readonly Dictionary<string, int> renewTries = new Dictionary<string, int>();
        DateTime lastReactivate = DateTime.MinValue;
        void CheckExpiryReminder()
        {
            DateTime now = DateTime.Now;
            var soon = items.Where(r => r.IsActive && r.ExpiresAt.HasValue && r.ExpiresAt.Value > now && (r.ExpiresAt.Value - now).TotalMinutes <= 5).ToList();

            // end of the working day: the switch turns itself off; if roles are about to expire that is said in the same notice
            if (autoRenew && (RenewWindow(ClockNow()) != "ok" || settings.AutoRenewDay != Settings.Today()))
            {
                int m = soon.Count > 0 ? (int)Math.Ceiling(soon.Min(r => (r.ExpiresAt.Value - now).TotalMinutes)) : 0;
                AutoRenewOff(soon.Count > 0 ? " Your PIM roles expire in " + m + (m == 1 ? " minute." : " minutes.") : "");
                if (soon.Count > 0) reminded = true;
            }
            else if (!autoRenew && settings.InWorkHours(ClockNow()) && settings.AutoRenewDay != Settings.Today() && settings.AutoRenewOffDay != Settings.Today())
                AutoRenewOn();                                           // a new working day has started (07:30): switch on by itself

            // Auto-renew never extends: every role that is active while the switch is on is remembered, and once it has
            // expired it is activated again (all remembered roles that have expired are done in one go).
            if (autoRenew && connected)
                foreach (RoleItem r in items) if (r.IsActive) renewPending.Add(r.Name);
            bool nearEnd = items.Any(r => r.IsActive && renewPending.Contains(r.Name) && r.ExpiresAt.HasValue && (r.ExpiresAt.Value - now).TotalSeconds <= 60);
            if (autoRenew && connected && !busy && !nearEnd && (now - lastReactivate).TotalSeconds >= 45
                && items.Any(r => !r.IsActive && renewPending.Contains(r.Name)))
            {
                lastReactivate = now;
                var again = ReactivateExpired();
            }

            if (soon.Count == 0) { reminded = false; return; }
            if (reminded || !connected) return;
            reminded = true;

            if (autoRenew) return;                                       // the switch is on: roles are re-activated after they expire
            int mins = (int)Math.Ceiling(soon.Min(r => (r.ExpiresAt.Value - now).TotalMinutes));
            Notify("Your PIM roles expire in " + mins + (mins == 1 ? " minute." : " minutes.") + " Activate them again if you still need them.", "warn");
        }

        // text for the renewal result: "for N hours (until about HH:mm)" when all renewed roles got the same duration
        string ForText(IEnumerable<RoleItem> roles)
        {
            var durs = roles.Select(x => AutoHours(x.Excluded)).Distinct().ToList();
            return durs.Count == 1 ? " for " + durs[0] + (durs[0] == 1 ? " hour" : " hours") + " (until about " + DateTime.Now.AddHours(durs[0]).ToString("HH:mm") + ")." : ".";
        }

        class RenewResult { public List<string> Done = new List<string>(); public List<string> Failed = new List<string>(); public string Error; }

        // cmd "extend" (selfExtend, for roles that are still active) or "activate" (for roles that have expired)
        async Task<RenewResult> RunRenew(string cmd, List<RoleItem> roles)
        {
            var res = new RenewResult();
            string just = justificationBox.Text.Trim(); if (just.Length == 0) just = "Admin work";
            // duration by time of day (AutoHours), the excluded role (SecurityAdministrator) with its own maximum: one call per duration
            foreach (var grp in roles.GroupBy(r => AutoHours(r.Excluded)))
            {
                var args = new Dictionary<string, object>
                {
                    { "indices", string.Join(",", grp.Select(r => r.Index.ToString(CultureInfo.InvariantCulture)).ToArray()) },
                    { "justification", just }, { "hours", grp.Key },
                    { "ticketNumber", ticketBox.Text.Trim() }, { "ticketSystem", ticketSystemBox.Text.Trim() }
                };
                try
                {
                    var resp = await worker.Call(cmd, args);
                    if (Json.Get(resp, "ok") != "True") throw new Exception(Json.Get(resp, "error"));
                    var d = Json.Dict(resp["data"]);
                    foreach (var x in Json.List(d != null && d.ContainsKey("Results") ? d["Results"] : null).Select(o => Json.Dict(o)).Where(o => o != null))
                    {
                        string why = Json.Get(x, "Reason"); if (why.Length == 0) why = Json.Get(x, "Error");
                        if (Json.Get(x, "Status") == "Success") res.Done.Add(Json.Get(x, "Role"));
                        else { res.Failed.Add(Json.Get(x, "Role")); res.Error = why; }
                    }
                }
                catch (Exception ex)
                {
                    res.Error = ex.Message;
                    res.Failed.AddRange(grp.Select(r => r.Name));
                }
            }
            return res;
        }

        async Task ReactivateExpired()
        {
            if (busy) return;
            SetBusy(true);
            busy = false; await LoadRoles(); SetBusy(true);          // fresh state and indices after the expiry
            var again = items.Where(r => !r.IsActive && renewPending.Contains(r.Name)).ToList();
            renewPending.RemoveWhere(n => items.Any(r => r.Name == n && r.IsActive));
            if (again.Count == 0) { SetBusy(false); return; }
            SetMessage("Re-activating " + again.Count + (again.Count == 1 ? " role" : " roles") + " automatically...", "info");
            string forText = ForText(again);
            var res = await RunRenew("activate", again);
            // a role that has just expired can still count as assigned for a minute: up to 4 attempts, 45 s apart
            var final = new List<string>();
            foreach (string n in again.Select(r => r.Name))
            {
                int tries; renewTries.TryGetValue(n, out tries); tries++;
                if (res.Done.Contains(n) || tries >= 4) { renewPending.Remove(n); renewTries.Remove(n); if (!res.Done.Contains(n)) final.Add(n); }
                else renewTries[n] = tries;
            }
            busy = false; await LoadRoles(); SetBusy(false);

            if (res.Failed.Count == 0)
                Notify(res.Done.Count + (res.Done.Count == 1 ? " role" : " roles") + " re-activated automatically" + forText, "ok");
            else if (final.Count > 0)
                Notify(res.Done.Count + " re-activated, " + final.Count + " failed: " + string.Join(", ", final.Take(4).ToArray()) + " (" + res.Error + ").", "warn");
            else if (res.Done.Count > 0)
                Notify(res.Done.Count + " re-activated; " + res.Failed.Count + " will be tried again in a minute.", "info");
            else
                SetMessage("Re-activation did not work yet (" + res.Error + "); trying again in a minute.", "info");
        }

        void HideToTray(bool balloon)
        {
            tray.Visible = true;
            Window.ShowInTaskbar = false;
            Window.Hide();
            if (balloon && !settings.MuteNotifications)
                tray.ShowBalloonTip(2000, "PIM Activator", "Still running in the system tray. Click the icon to open it.", Forms.ToolTipIcon.Info);
        }

        void RestoreFromTray()
        {
            Window.Show();
            Window.ShowInTaskbar = true;
            BringToFront();
            tray.Visible = false;
        }

        // "tray", "exit", or null (cancel)
        string AskCloseAction()
        {
            string result = null;
            var w = new Window
            {
                Title = "PIM Activator", Owner = Window, SizeToContent = SizeToContent.WidthAndHeight, ResizeMode = ResizeMode.NoResize,
                WindowStartupLocation = WindowStartupLocation.CenterOwner, ShowInTaskbar = false, FontFamily = Window.FontFamily, FontSize = 13
            };
            w.Resources = Window.Resources;
            w.SetResourceReference(Control.BackgroundProperty, "BgBrush");
            w.SetResourceReference(Control.ForegroundProperty, "InkBrush");
            w.SourceInitialized += delegate { ApplyChrome(w); };

            var title = new TextBlock { Text = "Close PIM Activator?", FontSize = 17, FontWeight = FontWeights.SemiBold };
            var text = new TextBlock { Text = "Keep it running in the system tray, or close the app completely?", TextWrapping = TextWrapping.Wrap, MaxWidth = 380, Margin = new Thickness(0, 8, 0, 24) };
            text.SetResourceReference(TextBlock.ForegroundProperty, "MutedBrush");

            Func<string, string, Button> make = delegate(string label, string style)
            {
                return new Button { Content = label, Style = (Style)Window.FindResource(style), Padding = new Thickness(18, 10, 18, 10), Margin = new Thickness(10, 0, 0, 0) };
            };
            Button cancel = make("Cancel", "GhostButton"); cancel.IsCancel = true;
            Button close = make("Close app", "GhostButton");
            Button keep = make("Keep in system tray", "GlowButton"); keep.IsDefault = true;
            close.Click += delegate { result = "exit"; w.Close(); };
            keep.Click += delegate { result = "tray"; w.Close(); };

            var row = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right };
            row.Children.Add(cancel); row.Children.Add(close); row.Children.Add(keep);
            var stack = new StackPanel { Margin = new Thickness(26, 22, 26, 22) };
            stack.Children.Add(title); stack.Children.Add(text); stack.Children.Add(row);
            w.Content = stack;
            w.ShowDialog();
            return result;
        }

        // The confirmation for "Activate all", in the same style as the close prompt (themed window, themed buttons).
        bool AskActivateAll(List<RoleItem> chosen, int hours)
        {
            bool yes = false;
            var w = new Window
            {
                Title = "PIM Activator", Owner = Window, SizeToContent = SizeToContent.WidthAndHeight, ResizeMode = ResizeMode.NoResize,
                WindowStartupLocation = WindowStartupLocation.CenterOwner, ShowInTaskbar = false, FontFamily = Window.FontFamily, FontSize = 13
            };
            w.Resources = Window.Resources;
            w.SetResourceReference(Control.BackgroundProperty, "BgBrush");
            w.SetResourceReference(Control.ForegroundProperty, "InkBrush");
            w.SourceInitialized += delegate { ApplyChrome(w); };

            var title = new TextBlock { Text = "Activate " + chosen.Count + (chosen.Count == 1 ? " role" : " roles") + " for " + hours + (hours == 1 ? " hour" : " hours") + "?",
                FontSize = 17, FontWeight = FontWeights.SemiBold };
            var list = new TextBlock { Text = string.Join("\n", chosen.Take(15).Select(r => r.Name).ToArray()) + (chosen.Count > 15 ? "\n..." : ""),
                TextWrapping = TextWrapping.Wrap, MaxWidth = 380, Margin = new Thickness(0, 10, 0, 6), LineHeight = 20 };
            list.SetResourceReference(TextBlock.ForegroundProperty, "MutedBrush");
            var note = new TextBlock { Text = "Justification and ticket are the ones in the window.", TextWrapping = TextWrapping.Wrap, MaxWidth = 380, Margin = new Thickness(0, 0, 0, 24), FontSize = 12 };
            note.SetResourceReference(TextBlock.ForegroundProperty, "MutedBrush");

            Func<string, string, Button> make = delegate(string label, string style)
            {
                return new Button { Content = label, Style = (Style)Window.FindResource(style), Padding = new Thickness(18, 10, 18, 10), Margin = new Thickness(10, 0, 0, 0) };
            };
            Button cancel = make("Cancel", "GhostButton"); cancel.IsCancel = true;
            Button go = make("Activate all", "GlowButton"); go.IsDefault = true;
            go.Click += delegate { yes = true; w.Close(); };

            var row = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right };
            row.Children.Add(cancel); row.Children.Add(go);
            var stack = new StackPanel { Margin = new Thickness(26, 22, 26, 22) };
            stack.Children.Add(title); stack.Children.Add(list); stack.Children.Add(note); stack.Children.Add(row);
            w.Content = stack;
            w.ShowDialog();
            return yes;
        }

        // ------------------------------------------------------------ theme
        void ApplyTheme()
        {
            int col = light ? 1 : 0;
            foreach (var kv in Palette)
                Window.Resources[kv.Key] = new SolidColorBrush((Color)ColorConverter.ConvertFromString(kv.Value[col]));
            try
            {
                ((GradientStop)Window.FindName("GlowA1")).Color = (Color)ColorConverter.ConvertFromString(light ? "#1FD21523" : "#33FF3B4A");
                ((GradientStop)Window.FindName("GlowA2")).Color = (Color)ColorConverter.ConvertFromString(light ? "#14FF2E93" : "#26FF2E93");
            }
            catch { }
            logo.Source = Img(light ? "assets.logo.png" : "assets.logo-dark.png");
            SegStyle(themeDark, !light);
            SegStyle(themeLight, light);
            foreach (RoleItem r in items) r.RefreshBrushes();
            SetPill(pillKind, pillText);
            ApplyChrome(Window);
            foreach (Window w in Application.Current.Windows) if (w != Window) ApplyChrome(w);
        }

        void SetTheme(bool toLight)
        {
            if (light == toLight) return;
            light = toLight; settings.Theme = light ? "light" : "dark"; settings.Save(); ApplyTheme();
        }

        // selected half of the switch = signal gradient with white text
        void SegStyle(Button b, bool on)
        {
            b.Background = on ? (Brush)Window.FindResource("GlowBrush") : Brushes.Transparent;
            if (on) b.Foreground = Brushes.White; else b.SetResourceReference(Control.ForegroundProperty, "MutedBrush");
        }

        bool Matches(RoleItem r)
        {
            string q = searchBox.Text.Trim();
            return q.Length == 0 || r.Name.IndexOf(q, StringComparison.OrdinalIgnoreCase) >= 0;
        }

        // ------------------------------------------------------------ title bar in the app colour (Windows 11)
        [System.Runtime.InteropServices.DllImport("dwmapi.dll")]
        static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int value, int size);

        void ApplyChrome(Window w)
        {
            try
            {
                IntPtr h = new System.Windows.Interop.WindowInteropHelper(w).Handle;
                if (h == IntPtr.Zero) return;
                int dark = light ? 0 : 1;
                DwmSetWindowAttribute(h, 20, ref dark, 4);                                  // dark caption buttons
                int bg = Bgr("BgBrush"), ink = Bgr("InkBrush");
                DwmSetWindowAttribute(h, 35, ref bg, 4);                                    // caption colour
                DwmSetWindowAttribute(h, 36, ref ink, 4);                                   // caption text
                DwmSetWindowAttribute(h, 34, ref bg, 4);                                    // window border
            }
            catch { }
        }

        int Bgr(string key)
        {
            Color c = ((SolidColorBrush)Window.Resources[key]).Color;
            return c.R | (c.G << 8) | (c.B << 16);
        }

        Brush GetBrush(string key) { return (Brush)Window.Resources[key]; }

        // ------------------------------------------------------------ small UI helpers
        void SetPill(string kind, string text)
        {
            pillKind = kind;
            pillText = text;
            statusTitle.Text = text;
            statusDot.SetResourceReference(Shapes.Shape.FillProperty, kind + "Ink");
        }

        // kind: info (grey), ok (green), warn (amber banner), error (red banner)
        void SetMessage(string text, string kind)
        {
            string first = text.Split('\n')[0].Trim();
            messageText.Text = first;
            messageText.SetResourceReference(TextBlock.ForegroundProperty,
                kind == "ok" ? "GreenInk" : kind == "error" ? "RedInk" : kind == "warn" ? "AmberInk" : "MutedBrush");

            log.Insert(0, DateTime.Now.ToString("HH:mm:ss") + "  " + text.Replace("\r", "").Replace("\n", "  |  ") + "\n");
            if (log.Length > 8000) log.Length = 8000;
            logText.Text = log.ToString().TrimEnd();

            if (kind == "error" || kind == "warn")
            {
                string t = kind == "error" ? "Red" : "Amber";
                errorBanner.SetResourceReference(Border.BackgroundProperty, t + "Tint");
                errorBanner.SetResourceReference(Border.BorderBrushProperty, t + "Ink");
                errorText.SetResourceReference(TextBlock.ForegroundProperty, t + "Ink");
                errorText.Text = text;
                errorBanner.Visibility = Visibility.Visible;
            }
            else if (kind == "ok" || text.StartsWith("Connecting") || text.StartsWith("Activating"))
                errorBanner.Visibility = Visibility.Collapsed;
        }

        void SetBusy(bool b)
        {
            busy = b;
            busyBar.Visibility = b ? Visibility.Visible : Visibility.Collapsed;
            UpdateState();
        }

        int SelectedHours()
        {
            var it = durationBox.SelectedItem as ComboBoxItem;
            return it == null ? 4 : (int)it.Tag;
        }

        void UpdateState()
        {
            int sel = items.Count(r => r.Selected);
            int eligible = items.Count(r => r.CanSelect && !r.Excluded);
            int active = items.Count(r => r.IsActive);
            bool ready = connected && !busy;
            activateSelected.Content = sel > 0 ? "Activate selected (" + sel + ")" : "Activate selected";
            activateSelected.IsEnabled = ready && sel > 0;
            activateAll.Content = eligible > 0 ? "Activate all (" + eligible + ")" : "Activate all";
            activateAll.IsEnabled = ready && eligible > 0;
            selectAllButton.IsEnabled = ready;
            clearButton.IsEnabled = ready;
            refreshButton.IsEnabled = !busy;
            signInButton.IsEnabled = !busy;

            // the role(s) that "Activate all" skips (excludeFromAll, default SecurityAdministrator) have their own button
            var excluded = items.Where(r => r.Excluded).ToList();
            bool anyExcludedInactive = excluded.Any(r => r.CanSelect);
            activateExcluded.Visibility = excluded.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
            if (excluded.Count > 0)
            {
                string shortName = Regex.Replace(excluded[0].Name, @"\s*\((Member|Owner)\)\s*$", "");
                int todo = excluded.Count(r => r.CanSelect);
                activateExcluded.Content = !anyExcludedInactive ? (excluded.Count == 1 ? shortName + " is active" : "Excluded roles are active")
                    : (excluded.Count == 1 ? "Activate " + shortName : "Activate " + todo + " excluded roles") + " (" + settings.ExcludedDurationHours + "h)";
                activateExcluded.IsEnabled = ready && anyExcludedInactive;
                string names = string.Join(", ", excluded.Select(r => r.Name).ToArray());
                activateExcluded.ToolTip = "Activates " + names + " for " + settings.ExcludedDurationHours + " hours, the maximum of its PIM policy, whatever the Duration box says. " +
                    "Justification and ticket are the ones above. \"Activate all\" leaves it out on purpose.";
                activateAll.ToolTip = "Activates every eligible role that is not active yet, except " + names + " (use its own button).";
            }
            else activateAll.ToolTip = "Activates every eligible role that is not active yet.";
            countText.Text = items.Count == 0 ? "" : items.Count + " eligible roles, " + active + " active";
            if (tray != null) tray.Text = active > 0 ? "PIM Activator - " + active + " active" : "PIM Activator";
            bool anyDir = dirView.Cast<object>().Any(), anyGrp = groupView.Cast<object>().Any();
            dirHeader.Visibility = anyDir ? Visibility.Visible : Visibility.Collapsed;
            groupHeader.Visibility = anyGrp ? Visibility.Visible : Visibility.Collapsed;
            // loading screen in the list area: while signing in and while the roles are fetched
            bool loading = busy && items.Count == 0;
            loadingPanel.Visibility = loading ? Visibility.Visible : Visibility.Collapsed;
            if (loading)
            {
                loadingTitle.Text = connected ? "Loading your PIM roles" : "Signing in";
                loadingText.Text = connected ? "Getting your eligible roles from Microsoft Entra..."
                    : demo ? "Demo mode: no real sign-in."
                    : "Complete the sign-in in the browser window that opened. This window continues by itself.";
            }
            // signed out and idle: a big Sign in button in the list area, and no list tools
            signInPanel.Visibility = !connected && !busy && items.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
            listTools.Visibility = connected || items.Count > 0 ? Visibility.Visible : Visibility.Collapsed;
            if (items.Count == 0)
                emptyText.Text = loading || !connected ? "" : "No eligible PIM roles found for this account.";
            else
                emptyText.Text = anyDir || anyGrp ? "" : "No roles match the filter.";
            // an empty text block still takes its margins: collapse it so the list does not get a scrollbar it does not need
            emptyText.Visibility = emptyText.Text.Length > 0 ? Visibility.Visible : Visibility.Collapsed;
        }

        void ShowText(string title, string text)
        {
            var w = new Window
            {
                Title = "PIM Activator - " + title, Width = 760, Height = 640, Owner = Window,
                WindowStartupLocation = WindowStartupLocation.CenterOwner
            };
            // Share the main window's theme brushes; a second window cannot see them otherwise (black page).
            w.Resources = Window.Resources;
            w.SourceInitialized += delegate { ApplyChrome(w); };
            w.SetResourceReference(Control.BackgroundProperty, "BgBrush");
            var tb = new TextBox
            {
                Text = text.Replace("\r\n", "\n").Replace("\n", Environment.NewLine), IsReadOnly = true, TextWrapping = TextWrapping.Wrap,
                BorderThickness = new Thickness(0), Padding = new Thickness(26, 20, 26, 20), FontSize = 13,
                FontFamily = new FontFamily("Segoe UI Variable Text, Segoe UI"),
                VerticalScrollBarVisibility = ScrollBarVisibility.Auto
            };
            tb.SetResourceReference(Control.BackgroundProperty, "BgBrush");
            tb.SetResourceReference(Control.ForegroundProperty, "InkBrush");
            w.Content = tb;
            w.Show();
        }

        // ------------------------------------------------------------ engine
        // First run: the app has no built-in app registration, so it asks for the client ID once. false = cancelled.
        // Same themed window and buttons as the close prompt.
        bool AskClientId()
        {
            if (demo || GraphAuth.ClientId.Length > 0) return true;
            string id = null;
            var w = new Window
            {
                Title = "PIM Activator", Owner = Window, SizeToContent = SizeToContent.WidthAndHeight, ResizeMode = ResizeMode.NoResize,
                WindowStartupLocation = WindowStartupLocation.CenterOwner, ShowInTaskbar = false, FontFamily = Window.FontFamily, FontSize = 13
            };
            w.Resources = Window.Resources;
            w.SetResourceReference(Control.BackgroundProperty, "BgBrush");
            w.SetResourceReference(Control.ForegroundProperty, "InkBrush");
            w.SourceInitialized += delegate { ApplyChrome(w); };

            var title = new TextBlock { Text = "Which app registration?", FontSize = 17, FontWeight = FontWeights.SemiBold };
            var text = new TextBlock { Text = "Enter the Application (client) ID of your Entra app registration. It is remembered. The tenant is taken from the account you sign in with.",
                TextWrapping = TextWrapping.Wrap, MaxWidth = 400, Margin = new Thickness(0, 8, 0, 16) };
            text.SetResourceReference(TextBlock.ForegroundProperty, "MutedBrush");
            var box = new TextBox { Style = (Style)Window.FindResource("FieldBox"), Tag = "00000000-0000-0000-0000-000000000000", Height = 38, Width = 400, HorizontalAlignment = HorizontalAlignment.Left };
            var err = new TextBlock { Text = "", Visibility = Visibility.Collapsed, Margin = new Thickness(0, 8, 0, 0), FontSize = 12, TextWrapping = TextWrapping.Wrap, MaxWidth = 400 };
            err.SetResourceReference(TextBlock.ForegroundProperty, "MutedBrush");

            Func<string, string, Button> make = delegate(string label, string style)
            {
                return new Button { Content = label, Style = (Style)Window.FindResource(style), Padding = new Thickness(18, 10, 18, 10), Margin = new Thickness(10, 0, 0, 0) };
            };
            Button cancel = make("Cancel", "GhostButton"); cancel.IsCancel = true;
            Button save = make("Save", "GlowButton"); save.IsDefault = true;
            save.Click += delegate
            {
                if (!GraphAuth.IsClientId(box.Text))
                {
                    err.Text = "That is not a client ID. It looks like 00000000-0000-0000-0000-000000000000.";
                    err.Visibility = Visibility.Visible;
                    return;
                }
                id = box.Text.Trim(); w.Close();
            };

            var row = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right, Margin = new Thickness(0, 22, 0, 0) };
            row.Children.Add(cancel); row.Children.Add(save);
            var stack = new StackPanel { Margin = new Thickness(26, 22, 26, 22) };
            stack.Children.Add(title); stack.Children.Add(text); stack.Children.Add(box); stack.Children.Add(err); stack.Children.Add(row);
            w.Content = stack;
            w.Loaded += delegate { box.Focus(); };
            w.ShowDialog();
            if (id == null) return false;
            try { GraphAuth.SaveClientId(id); } catch (Exception ex) { SetMessage("Could not save the client ID: " + ex.Message, "error"); return false; }
            return true;
        }

        async Task Connect()
        {
            if (busy) return;
            if (!AskClientId()) return;
            SetBusy(true);
            try
            {
                if (worker != null) { worker.Dispose(); worker = null; }
                connected = false;
                items.Clear();
                worker = demo ? (IWorker)new DemoWorker(demoSoon) : new GraphWorker();
                worker.Log += delegate(string m) { Window.Dispatcher.BeginInvoke(new Action(delegate { SetMessage(m, "info"); })); };

                SetPill("Amber", "Signing in");
                accountText.Text = "Complete the Microsoft sign-in in your browser...";
                SetMessage("Connecting to Microsoft Graph. A browser window opens for sign-in.", "info");
                var r = await worker.Call("init", null);
                if (Json.Get(r, "ok") != "True") throw new Exception(Json.Get(r, "error"));
                var d = Json.Dict(r["data"]);
                if (d == null || Json.Get(d, "Status") != "Success")
                {
                    string errs = d == null ? "No answer from the engine." : string.Join(" ", Json.List(d.ContainsKey("Errors") ? d["Errors"] : null).Select(x => Json.Str(x)).ToArray());
                    throw new Exception(errs);
                }
                connected = true;
                accountText.Text = Json.Get(d, "Account");
                SetPill("Green", "Connected");
                SetMessage("Connected.", "ok");
                busy = false;
                await LoadRoles();
            }
            catch (Exception ex)
            {
                connected = false;
                accountText.Text = "Not signed in";
                SetPill("Red", "Not connected");
                SetMessage(ex.Message, "error");
            }
            finally { SetBusy(false); }
        }

        async Task LoadRoles()
        {
            if (busy && !connected) return;
            bool wasBusy = busy;
            SetBusy(true);
            try
            {
                var rr = await worker.Call("roles", null);
                if (Json.Get(rr, "ok") != "True") throw new Exception(Json.Get(rr, "error"));
                var ra = await worker.Call("active", null);
                var expiry = new Dictionary<string, DateTime>();
                if (Json.Get(ra, "ok") == "True")
                    foreach (object o in Json.List(ra["data"]))
                    {
                        var d = Json.Dict(o); int secs, mins;
                        if (d == null) continue;
                        if (int.TryParse(Json.Get(d, "SecondsLeft"), out secs)) expiry[Json.Get(d, "RoleName")] = DateTime.Now.AddSeconds(secs);
                        else if (int.TryParse(Json.Get(d, "MinutesLeft"), out mins)) expiry[Json.Get(d, "RoleName")] = DateTime.Now.AddMinutes(mins);
                    }

                var keep = new HashSet<string>(items.Where(r => r.Selected).Select(r => r.Name));
                items.Clear();
                foreach (object o in Json.List(rr["data"]))
                {
                    var d = Json.Dict(o);
                    if (d == null) continue;
                    string name = Json.Get(d, "RoleName");
                    var item = new RoleItem { Name = name, PimType = Json.Get(d, "PimType"), Brushes = GetBrush, Excluded = settings.IsExcluded(name) };
                    int idx; int.TryParse(Json.Get(d, "Index"), out idx); item.Index = idx;
                    DateTime until;
                    if (expiry.TryGetValue(name, out until)) item.ExpiresAt = until;
                    item.IsActive = Json.Get(d, "IsActive") == "True";
                    item.Selected = keep.Contains(name);
                    item.PropertyChanged += delegate(object s, PropertyChangedEventArgs e) { if (e.PropertyName == "Selected" || e.PropertyName == "IsActive") UpdateState(); };
                    items.Add(item);
                }
                foreach (object w in Json.List(rr.ContainsKey("warnings") ? rr["warnings"] : null))
                    SetMessage(Json.Str(w), "error");
            }
            catch (Exception ex) { SetMessage("Could not load roles: " + ex.Message, "error"); }
            finally { SetBusy(wasBusy); }
        }

        async Task Activate(List<RoleItem> chosen, bool all)
        {
            if (busy || chosen.Count == 0) return;
            string just = justificationBox.Text.Trim();
            if (just.Length == 0) { SetMessage("Enter a justification first.", "error"); justificationBox.Focus(); return; }
            int hours = SelectedHours();
            if (all)
            {
                if (!AskActivateAll(chosen, hours)) return;
            }

            settings.Justification = just; settings.TicketSystem = ticketSystemBox.Text.Trim(); settings.DurationHours = hours; settings.Save();
            SetBusy(true);
            SetMessage("Activating " + chosen.Count + (chosen.Count == 1 ? " role..." : " roles..."), "info");
            string summary = null; string kind = "ok";
            try
            {
                // the Duration box applies to normal roles; the excluded role(s) (SecurityAdministrator) always get their own,
                // shorter maximum (default 2 hours), whichever button starts the activation: one call per duration
                var results = new List<Dictionary<string, object>>();
                var okParts = new List<string>();
                foreach (var grp in chosen.GroupBy(r => r.Excluded ? settings.ExcludedDurationHours : hours))
                {
                    var args = new Dictionary<string, object>
                    {
                        { "indices", string.Join(",", grp.Select(r => r.Index.ToString(CultureInfo.InvariantCulture)).ToArray()) },
                        { "justification", just }, { "hours", grp.Key },
                        { "ticketNumber", ticketBox.Text.Trim() }, { "ticketSystem", ticketSystemBox.Text.Trim() }
                    };
                    var resp = await worker.Call("activate", args);
                    if (Json.Get(resp, "ok") != "True") throw new Exception(Json.Get(resp, "error"));
                    var d = Json.Dict(resp["data"]);
                    if (d != null && d.ContainsKey("error")) throw new Exception(Json.Get(d, "error"));
                    var part = Json.List(d == null || !d.ContainsKey("Results") ? null : d["Results"]).Select(x => Json.Dict(x)).Where(x => x != null).ToList();
                    results.AddRange(part);
                    int okHere = part.Count(x => Json.Get(x, "Status") == "Success");
                    if (okHere > 0) okParts.Add(okHere + " activated for " + grp.Key + (grp.Key == 1 ? " hour" : " hours"));
                }
                int okCount = results.Count(x => Json.Get(x, "Status") == "Success");
                var failed = results.Where(x => Json.Get(x, "Status") != "Success").ToList();
                var sb = new StringBuilder();
                sb.Append((okParts.Count > 0 ? string.Join(", ", okParts.ToArray()) : "0 activated") + (failed.Count > 0 ? ", " + failed.Count + " failed." : "."));
                foreach (var x in failed.Take(6))
                {
                    string why = Json.Get(x, "Reason"); if (why.Length == 0) why = Json.Get(x, "Error");
                    sb.Append("\n" + Json.Get(x, "Role") + ": " + why);
                }
                summary = sb.ToString();
                if (failed.Count > 0) kind = okCount > 0 ? "warn" : "error";
                foreach (RoleItem it in chosen) it.Selected = false;
            }
            catch (Exception ex) { summary = "Activation failed: " + ex.Message; kind = "error"; }

            busy = false;
            await LoadRoles();
            SetBusy(false);
            SetMessage(summary, kind);
        }
    }
}
