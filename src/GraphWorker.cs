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
// PIM Activator - talks to Microsoft Graph directly (no PowerShell, no modules). ASCII only; C# 5.
// Interactive sign-in and the PIM Graph calls.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using Microsoft.Win32;
using System.Net;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;

namespace PimActivator
{
    public sealed class GraphException : Exception
    {
        public readonly string Body;
        public GraphException(string message, string body) : base(message) { Body = body ?? ""; }
    }

    // Interactive sign-in: authorization code + PKCE in the system browser, redirect to http://localhost:<port>.
    public sealed class GraphAuth
    {
        // There is no built-in app registration: the app asks for the client ID once and keeps it in registration.json
        // ({"clientId": "...", "tenantId": "..."}) in the settings folder (Settings.Dir). PIM_CLIENT_ID / PIM_TENANT_ID override the file.
        // No tenant = "organizations": whoever signs in decides the tenant (the app registration must be multi-tenant).
        public static string ClientId { get { return Registration("PIM_CLIENT_ID", "clientId", ""); } }
        public static string TenantId { get { return Registration("PIM_TENANT_ID", "tenantId", "organizations"); } }
        static string RegistrationFile { get { return System.IO.Path.Combine(Settings.Dir, "registration.json"); } }
        static string Registration(string envName, string key, string def)
        {
            string v = (Environment.GetEnvironmentVariable(envName) ?? "").Trim();
            if (v.Length == 0)
            {
                try
                {
                    if (System.IO.File.Exists(RegistrationFile))
                        v = Json.Get(Json.Dict(Json.Read(System.IO.File.ReadAllText(RegistrationFile, System.Text.Encoding.UTF8))), key).Trim();
                }
                catch { v = ""; }
            }
            return v.Length > 0 ? v : def;
        }
        public static bool IsClientId(string s)
        {
            return s != null && Regex.IsMatch(s.Trim(), "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$");
        }
        public static void SaveClientId(string id)
        {
            var d = new Dictionary<string, object>();
            try
            {
                if (System.IO.File.Exists(RegistrationFile))
                {
                    var old = Json.Dict(Json.Read(System.IO.File.ReadAllText(RegistrationFile, System.Text.Encoding.UTF8)));
                    if (old != null) d = old;
                }
            }
            catch { d = new Dictionary<string, object>(); }
            d["clientId"] = id.Trim();
            System.IO.Directory.CreateDirectory(Settings.Dir);
            System.IO.File.WriteAllText(RegistrationFile, Json.Write(d), new System.Text.UTF8Encoding(false));
        }
        static readonly string[] Scopes =
        {
            "RoleEligibilitySchedule.Read.Directory",
            "RoleAssignmentSchedule.ReadWrite.Directory",
            "RoleManagement.ReadWrite.Directory",
            "PrivilegedEligibilitySchedule.Read.AzureADGroup",
            "PrivilegedAssignmentSchedule.ReadWrite.AzureADGroup",
            "Directory.Read.All"
        };
        static string ScopeString
        {
            get { return "openid profile offline_access " + string.Join(" ", Scopes.Select(s => "https://graph.microsoft.com/" + s).ToArray()); }
        }
        static string TokenUrl { get { return "https://login.microsoftonline.com/" + TenantId + "/oauth2/v2.0/token"; } }

        readonly HttpClient http;
        string access, refresh;
        DateTime expiresUtc = DateTime.MinValue;

        public GraphAuth(HttpClient http) { this.http = http; }

        static string B64Url(byte[] b) { return Convert.ToBase64String(b).TrimEnd('=').Replace('+', '-').Replace('/', '_'); }
        static byte[] Rand(int n) { var b = new byte[n]; using (var r = RandomNumberGenerator.Create()) r.GetBytes(b); return b; }

        static int FreePort()
        {
            var l = new TcpListener(IPAddress.Loopback, 0);
            l.Start();
            int p = ((IPEndPoint)l.LocalEndpoint).Port;
            l.Stop();
            return p;
        }

        const string DonePage =
            "<!doctype html><meta charset=\"utf-8\"><title>{2}</title>" +
            "<body style=\"margin:0;height:100vh;display:grid;place-items:center;background:#2B2C34;color:#F5F5F9;font-family:Segoe UI,sans-serif\">" +
            "<div style=\"text-align:center\"><div style=\"width:64px;height:4px;margin:0 auto 22px;background:linear-gradient(90deg,#D21523,#FF3B4A,#FF2E93);border-radius:2px\"></div>" +
            "<h2 style=\"margin:0 0 8px\">{0}</h2><p style=\"color:#A9AAB8;margin:0\">{1}</p></div>{3}</body>";

        // ---- closing the sign-in window --------------------------------------------------------------
        // A page cannot close a tab it did not open, and we must never close the user's other tabs. So the
        // sign-in opens in its own Edge/Chrome app window (--app), and that window, recognised by the exact
        // title of the "Signed in" page, is closed when sign-in is done. Other browsers: a normal tab.
        const string DoneTitle = "PIM Activator - signed in";
        const string FailTitle = "PIM Activator - sign-in failed";
        const uint WM_CLOSE = 0x0010;
        delegate bool EnumProc(IntPtr h, IntPtr lp);
        [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc cb, IntPtr lp);
        [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder sb, int max);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder sb, int max);
        [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);

        static string BrowserExe()
        {
            try
            {
                string prog = Convert.ToString(Registry.GetValue(
                    @"HKEY_CURRENT_USER\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice", "ProgId", null)) ?? "";
                string exe = prog.StartsWith("MSEdge", StringComparison.OrdinalIgnoreCase) ? "msedge.exe"
                           : prog.StartsWith("Chrome", StringComparison.OrdinalIgnoreCase) ? "chrome.exe" : null;
                if (exe == null) return null;
                foreach (string root in new[] { "HKEY_LOCAL_MACHINE", "HKEY_CURRENT_USER" })
                {
                    string p = Convert.ToString(Registry.GetValue(root + @"\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\" + exe, "", null));
                    if (!string.IsNullOrEmpty(p) && File.Exists(p)) return p;
                }
                string pf = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
                string pf86 = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86);
                string[] known = exe == "msedge.exe"
                    ? new[] { Path.Combine(pf86, "Microsoft", "Edge", "Application", "msedge.exe"), Path.Combine(pf, "Microsoft", "Edge", "Application", "msedge.exe") }
                    : new[] { Path.Combine(pf, "Google", "Chrome", "Application", "chrome.exe"), Path.Combine(pf86, "Google", "Chrome", "Application", "chrome.exe") };
                return known.FirstOrDefault(File.Exists);
            }
            catch { return null; }
        }

        static async Task CloseSignInWindow()
        {
            try
            {
                await Task.Delay(1500);    // let the "Signed in" page be seen for a moment
                for (int i = 0; i < 12; i++)
                {
                    bool found = false;
                    EnumWindows(delegate(IntPtr h, IntPtr lp)
                    {
                        if (!IsWindowVisible(h)) return true;
                        var cls = new StringBuilder(64); GetClassName(h, cls, 64);
                        if (cls.ToString() != "Chrome_WidgetWin_1") return true;
                        var title = new StringBuilder(256); GetWindowText(h, title, 256);
                        if (title.ToString() != DoneTitle) return true;
                        PostMessage(h, WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
                        found = true;
                        return true;
                    }, IntPtr.Zero);
                    if (found) return;
                    await Task.Delay(300);
                }
            }
            catch { }
        }

        public async Task SignIn()
        {
            if (ClientId.Length == 0) throw new Exception("No client ID is set. Enter the Application (client) ID of your Entra app registration (or set PIM_CLIENT_ID).");
            int port = FreePort();
            string redirect = "http://localhost:" + port;
            string verifier = B64Url(Rand(48));
            string challenge;
            using (var sha = SHA256.Create()) challenge = B64Url(sha.ComputeHash(Encoding.ASCII.GetBytes(verifier)));
            string state = B64Url(Rand(16));
            string url = "https://login.microsoftonline.com/" + TenantId + "/oauth2/v2.0/authorize" +
                "?client_id=" + ClientId + "&response_type=code&response_mode=query" +
                "&redirect_uri=" + Uri.EscapeDataString(redirect) + "&scope=" + Uri.EscapeDataString(ScopeString) +
                "&state=" + state + "&code_challenge=" + challenge + "&code_challenge_method=S256&prompt=select_account";

            var listener = new HttpListener();
            listener.Prefixes.Add(redirect + "/");
            listener.Start();
            string code = null;
            try
            {
                string browser = Settings.Load().CloseBrowserAfterSignIn ? BrowserExe() : null;
                if (browser != null)
                    Process.Start(new ProcessStartInfo(browser, "--app=\"" + url + "\" --window-size=520,760") { UseShellExecute = false });
                else
                    Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
                DateTime deadline = DateTime.UtcNow.AddMinutes(5);
                while (code == null)
                {
                    var ctxTask = listener.GetContextAsync();
                    var done = await Task.WhenAny(ctxTask, Task.Delay(deadline - DateTime.UtcNow));
                    if (done != ctxTask) throw new Exception("Sign-in timed out after 5 minutes. Press Sign in to try again.");
                    var ctx = ctxTask.Result;
                    var q = ctx.Request.QueryString;
                    string err = q["error"], c = q["code"];
                    if (err == null && c == null) { ctx.Response.StatusCode = 404; ctx.Response.Close(); continue; }   // e.g. favicon

                    string page = string.Format(DonePage, err == null ? "Signed in" : "Sign-in failed",
                        err == null ? "You can close this window and go back to PIM Activator." : WebUtility.HtmlEncode(q["error_description"] ?? err),
                        err == null ? DoneTitle : FailTitle,
                        err == null && browser == null ? "<script>setTimeout(function(){{window.close()}},1500)</script>" : "");
                    byte[] bytes = Encoding.UTF8.GetBytes(page);
                    ctx.Response.ContentType = "text/html; charset=utf-8";
                    ctx.Response.ContentLength64 = bytes.Length;
                    ctx.Response.OutputStream.Write(bytes, 0, bytes.Length);
                    ctx.Response.Close();

                    if (err != null) throw new Exception("Sign-in failed: " + (q["error_description"] ?? err));
                    if (q["state"] != state) throw new Exception("Sign-in failed: the answer did not match the request.");
                    code = c;
                    if (browser != null) { var ignore = CloseSignInWindow(); }   // runs while the token exchange continues
                }
            }
            finally { listener.Close(); }

            await Token(new Dictionary<string, string>
            {
                { "grant_type", "authorization_code" }, { "code", code }, { "redirect_uri", redirect }, { "code_verifier", verifier }
            });
        }

        async Task Token(Dictionary<string, string> form)
        {
            form["client_id"] = ClientId;
            form["scope"] = ScopeString;
            var resp = await http.PostAsync(TokenUrl, new FormUrlEncodedContent(form));
            var d = Json.Dict(Json.Read(await resp.Content.ReadAsStringAsync()));
            if (!resp.IsSuccessStatusCode || d == null || !d.ContainsKey("access_token"))
                throw new Exception("Sign-in failed: " + (d == null ? resp.ReasonPhrase : Json.Get(d, "error_description").Split('\r', '\n')[0]));
            access = Json.Get(d, "access_token");
            if (d.ContainsKey("refresh_token")) refresh = Json.Get(d, "refresh_token");
            int secs; if (!int.TryParse(Json.Get(d, "expires_in"), out secs)) secs = 3600;
            expiresUtc = DateTime.UtcNow.AddSeconds(secs);
        }

        public async Task<string> GetToken()
        {
            if (access == null) throw new Exception("Not signed in.");
            if (DateTime.UtcNow > expiresUtc.AddMinutes(-5))
            {
                if (refresh == null) throw new Exception("Your sign-in expired. Press Sign in.");
                await Token(new Dictionary<string, string> { { "grant_type", "refresh_token" }, { "refresh_token", refresh } });
            }
            return access;
        }

        public void ForceRefresh() { expiresUtc = DateTime.MinValue; }
    }

    public sealed class GraphWorker : IWorker
    {
        const string Base = "https://graph.microsoft.com/v1.0";

        class Role
        {
            public int Index;
            public string Name, Type, DefId, ScopeId, GroupId, AccessId;
            public bool Active;
            public DateTime? Until;
        }

        readonly HttpClient http;
        readonly GraphAuth auth;
        string principalId;
        List<Role> cache = new List<Role>();

        public event Action<string> Log;

        public GraphWorker()
        {
            // TLS 1.2 for Microsoft endpoints, and the Windows proxy with the signed-in user's credentials.
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
            var handler = new HttpClientHandler { UseProxy = true, Proxy = WebRequest.GetSystemWebProxy(), UseDefaultCredentials = true };
            handler.Proxy.Credentials = CredentialCache.DefaultCredentials;
            http = new HttpClient(handler);
            http.Timeout = TimeSpan.FromMinutes(2);
            http.DefaultRequestHeaders.UserAgent.ParseAdd("PimActivator/1.0");
            auth = new GraphAuth(http);
        }

        public void Dispose() { http.Dispose(); }

        public Task<Dictionary<string, object>> Call(string cmd, Dictionary<string, object> args)
        {
            return Task.Run(async delegate
            {
                var res = new Dictionary<string, object> { { "ok", true } };
                try
                {
                    switch (cmd)
                    {
                        case "init": res["data"] = await Init(); break;
                        case "roles": res["data"] = await LoadRoles(res); break;
                        case "active": res["data"] = ActiveList(); break;
                        case "activate": res["data"] = await Activate(args, false); break;
                        case "extend": res["data"] = await Activate(args, true); break;     // selfExtend for roles that are still active
                        default: throw new Exception("Unknown command: " + cmd);
                    }
                }
                catch (Exception ex)
                {
                    res["ok"] = false;
                    res["error"] = ex is GraphException ? FriendlyReason(ex.Message + " " + ((GraphException)ex).Body) ?? ex.Message : Describe(ex);
                }
                return res;
            });
        }

        // "An error occurred while sending the request." hides the real cause in the inner exceptions.
        static string Describe(Exception ex)
        {
            var parts = new List<string>();
            for (Exception e = ex; e != null; e = e.InnerException)
                if (!parts.Contains(e.Message)) parts.Add(e.Message);
            return string.Join(" - ", parts.ToArray());
        }

        // ------------------------------------------------------------ HTTP
        async Task<Dictionary<string, object>> Send(HttpMethod method, string url, object body)
        {
            for (int attempt = 0; ; attempt++)
            {
                var req = new HttpRequestMessage(method, url.StartsWith("http") ? url : Base + url);
                req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", await auth.GetToken());
                if (body != null) req.Content = new StringContent(Json.Write(body), Encoding.UTF8, "application/json");
                var resp = await http.SendAsync(req);
                string text = await resp.Content.ReadAsStringAsync();
                if ((int)resp.StatusCode == 401 && attempt == 0) { auth.ForceRefresh(); continue; }
                if (!resp.IsSuccessStatusCode)
                {
                    string msg = resp.ReasonPhrase;
                    try
                    {
                        var e = Json.Dict(Json.Dict(Json.Read(text))["error"]);
                        string m = Json.Get(e, "message"); if (m.Length > 0) msg = m;
                    }
                    catch { }
                    throw new GraphException(msg, text);
                }
                if (string.IsNullOrWhiteSpace(text)) return new Dictionary<string, object>();
                return Json.Dict(Json.Read(text)) ?? new Dictionary<string, object>();
            }
        }

        async Task<List<Dictionary<string, object>>> GetAll(string url)
        {
            var all = new List<Dictionary<string, object>>();
            while (!string.IsNullOrEmpty(url))
            {
                var page = await Send(HttpMethod.Get, url, null);
                if (page.ContainsKey("value")) foreach (object o in Json.List(page["value"])) { var d = Json.Dict(o); if (d != null) all.Add(d); }
                url = Json.Get(page, "@odata.nextLink");
            }
            return all;
        }

        static string Filter(string pid, string extra)
        {
            return "?$filter=" + Uri.EscapeDataString("principalId eq '" + pid + "'" + extra);
        }

        static DateTime? ParseEnd(string s)
        {
            if (string.IsNullOrEmpty(s)) return null;
            DateTime d;
            if (DateTime.TryParse(s, CultureInfo.InvariantCulture, DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal, out d)) return d;
            return null;
        }

        // ------------------------------------------------------------ commands
        async Task<object> Init()
        {
            Action<string> log = Log; if (log != null) log("Opening your browser for the Microsoft sign-in...");
            await auth.SignIn();
            var me = await Send(HttpMethod.Get, "/me?$select=id,userPrincipalName", null);
            principalId = Json.Get(me, "id");
            return new Dictionary<string, object>
            {
                { "Status", "Success" }, { "Account", Json.Get(me, "userPrincipalName") }, { "Errors", new List<object>() }
            };
        }

        async Task<object> LoadRoles(Dictionary<string, object> res)
        {
            if (principalId == null) throw new Exception("Not signed in.");
            var list = new List<Role>();
            var warnings = new List<object>();
            var seen = new HashSet<string>();
            DateTime now = DateTime.UtcNow;

            // Directory roles
            try
            {
                var defs = new Dictionary<string, string>();
                foreach (var d in await GetAll("/roleManagement/directory/roleDefinitions?$select=id,displayName")) defs[Json.Get(d, "id")] = Json.Get(d, "displayName");
                var elig = await GetAll("/roleManagement/directory/roleEligibilityScheduleInstances" + Filter(principalId, ""));
                var act = await GetAll("/roleManagement/directory/roleAssignmentScheduleInstances" + Filter(principalId, " and assignmentType eq 'Activated'"));
                var until = new Dictionary<string, DateTime>();
                foreach (var a in act)
                {
                    DateTime? end = ParseEnd(Json.Get(a, "endDateTime"));
                    if (end.HasValue && end.Value <= now) continue;
                    string id = Json.Get(a, "roleDefinitionId");
                    DateTime far = end ?? now.AddYears(1);
                    DateTime cur;
                    if (!until.TryGetValue(id, out cur) || far > cur) until[id] = far;
                }
                foreach (var e in elig)
                {
                    string defId = Json.Get(e, "roleDefinitionId");
                    string scope = Json.Get(e, "directoryScopeId"); if (scope.Length == 0) scope = "/";
                    if (!seen.Add("dir|" + defId + "|" + scope)) continue;
                    string name; if (!defs.TryGetValue(defId, out name)) name = defId;
                    var r = new Role { Name = name, Type = "DirectoryRole", DefId = defId, ScopeId = scope };
                    DateTime u; if (until.TryGetValue(defId, out u)) { r.Active = true; r.Until = u; }
                    list.Add(r);
                }
            }
            catch (Exception ex) { warnings.Add("Directory roles error: " + ex.Message); }

            // PIM for groups
            try
            {
                var elig = await GetAll("/identityGovernance/privilegedAccess/group/eligibilityScheduleInstances" + Filter(principalId, ""));
                var act = await GetAll("/identityGovernance/privilegedAccess/group/assignmentScheduleInstances" + Filter(principalId, ""));
                var until = new Dictionary<string, DateTime>();
                foreach (var a in act)
                {
                    DateTime? end = ParseEnd(Json.Get(a, "endDateTime"));
                    if (!end.HasValue || end.Value <= now) continue;
                    string key = Json.Get(a, "groupId") + "|" + Json.Get(a, "accessId");
                    DateTime cur;
                    if (!until.TryGetValue(key, out cur) || end.Value > cur) until[key] = end.Value;
                }
                var names = new Dictionary<string, string>();
                foreach (string gid in elig.Select(e => Json.Get(e, "groupId")).Where(g => g.Length > 0).Distinct())
                {
                    try { names[gid] = Json.Get(await Send(HttpMethod.Get, "/groups/" + gid + "?$select=displayName", null), "displayName"); }
                    catch { names[gid] = gid; }
                }
                foreach (var e in elig)
                {
                    string gid = Json.Get(e, "groupId"), access = Json.Get(e, "accessId");
                    if (!seen.Add("grp|" + gid + "|" + access)) continue;
                    string gname; if (!names.TryGetValue(gid, out gname) || gname.Length == 0) gname = gid;
                    string display = gname;
                    var r = new Role
                    {
                        Name = display + (access == "member" ? " (Member)" : " (Owner)"), Type = "Group", GroupId = gid, AccessId = access
                    };
                    DateTime u; if (until.TryGetValue(gid + "|" + access, out u)) { r.Active = true; r.Until = u; }
                    list.Add(r);
                }
            }
            catch (Exception ex) { warnings.Add("PIM groups error: " + ex.Message); }

            list.Sort((a, b) => string.Compare(a.Name, b.Name, StringComparison.CurrentCultureIgnoreCase));
            for (int i = 0; i < list.Count; i++) list[i].Index = i + 1;
            cache = list;
            if (warnings.Count > 0) res["warnings"] = warnings;

            return list.Select(r => (object)new Dictionary<string, object>
            {
                { "Index", r.Index }, { "RoleName", r.Name }, { "PimType", r.Type }, { "IsActive", r.Active }
            }).ToList();
        }

        object ActiveList()
        {
            DateTime now = DateTime.UtcNow;
            return cache.Where(r => r.Active && r.Until.HasValue).OrderBy(r => r.Until.Value).Select(r => (object)new Dictionary<string, object>
            {
                { "RoleName", r.Name }, { "PimType", r.Type }, { "MinutesLeft", (int)Math.Floor((r.Until.Value - now).TotalMinutes) },
                { "SecondsLeft", (int)Math.Floor((r.Until.Value - now).TotalSeconds) }
            }).ToList();
        }

        // extend = false: selfActivate the roles that are not active. extend = true: selfExtend the roles that are active
        // (used by the automatic renewal shortly before they expire).
        async Task<object> Activate(Dictionary<string, object> a, bool extend)
        {
            if (principalId == null || cache.Count == 0) throw new Exception("Load the roles first.");
            var wanted = new HashSet<int>();
            foreach (string part in Json.Str(a["indices"]).Split(','))
            { int n; if (int.TryParse(part.Trim(), out n)) wanted.Add(n); }
            var todo = cache.Where(r => wanted.Contains(r.Index) && r.Active == extend).ToList();
            if (todo.Count == 0) throw new Exception("No activatable roles matched the selection.");

            int hours = Convert.ToInt32(a["hours"]);
            string just = Json.Str(a["justification"]);
            string ticket = a.ContainsKey("ticketNumber") ? Json.Str(a["ticketNumber"]) : "";
            string system = a.ContainsKey("ticketSystem") ? Json.Str(a["ticketSystem"]) : "";

            var results = new List<object>();
            foreach (Role r in todo)
            {
                var body = new Dictionary<string, object>
                {
                    { "action", extend ? "selfExtend" : "selfActivate" }, { "principalId", principalId }, { "justification", just },
                    { "scheduleInfo", new Dictionary<string, object>
                        {
                            { "startDateTime", DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss'Z'", CultureInfo.InvariantCulture) },
                            { "expiration", new Dictionary<string, object> { { "type", "afterDuration" }, { "duration", "PT" + hours + "H" } } }
                        } }
                };
                if (ticket.Length > 0)
                {
                    var t = new Dictionary<string, object> { { "ticketNumber", ticket } };
                    if (system.Length > 0) t["ticketSystem"] = system;
                    body["ticketInfo"] = t;
                }
                string url;
                if (r.Type == "Group")
                {
                    body["groupId"] = r.GroupId; body["accessId"] = r.AccessId;
                    url = "/identityGovernance/privilegedAccess/group/assignmentScheduleRequests";
                }
                else
                {
                    body["roleDefinitionId"] = r.DefId; body["directoryScopeId"] = r.ScopeId;
                    url = "/roleManagement/directory/roleAssignmentScheduleRequests";
                }
                try
                {
                    var made = await Send(HttpMethod.Post, url, body);
                    // A request that Entra accepts (HTTP 201) can still end as Denied/Failed, or wait for approval: for an extension that
                    // means the role is NOT extended, so it is reported as failed and the caller re-activates the role after it expires.
                    string st = Json.Get(made, "status");
                    if (extend && (st == "Denied" || st == "Failed" || st == "Canceled" || st == "Revoked" || st == "PendingApproval"))
                        results.Add(new Dictionary<string, object> { { "Role", r.Name }, { "Status", "Failed" }, { "Error", "Extension status: " + st },
                            { "Reason", st == "PendingApproval" ? "Extension needs approval" : "Extension was refused (" + st + ")" } });
                    else
                        results.Add(new Dictionary<string, object> { { "Role", r.Name }, { "Status", "Success" }, { "Error", null }, { "Reason", null } });
                }
                catch (Exception ex)
                {
                    string all = ex.Message + " " + (ex is GraphException ? ((GraphException)ex).Body : "");
                    results.Add(new Dictionary<string, object> { { "Role", r.Name }, { "Status", "Failed" }, { "Error", ex.Message }, { "Reason", FriendlyReason(all) } });
                }
            }
            return new Dictionary<string, object> { { "Results", results } };
        }

        // Same categories as the PowerShell library.
        static string FriendlyReason(string text)
        {
            if (Regex.IsMatch(text, "RoleAssignmentExists")) return "Already assigned - may still be deactivating, try again in a few minutes";
            if (Regex.IsMatch(text, "TicketingRule")) return "Ticket number required by policy";
            if (Regex.IsMatch(text, "MfaRule")) return "MFA required - complete MFA prompt and retry";
            if (Regex.IsMatch(text, "ApprovalRequired")) return "Requires approval from a PIM admin";
            if (Regex.IsMatch(text, "ExpirationRule")) return "Requested duration exceeds policy maximum";
            if (Regex.IsMatch(text, "JustificationRule")) return "Justification does not meet policy requirements";
            return null;
        }
    }
}
