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
// PIM Activator - IWorker contract, JSON helpers and the offline demo worker.
// ASCII only; C# 5 (built with the .NET Framework compiler that ships with Windows).
using System;
using System.Collections;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;

namespace PimActivator
{
    public interface IWorker : IDisposable
    {
        event Action<string> Log;
        Task<Dictionary<string, object>> Call(string cmd, Dictionary<string, object> args);
    }

    public static class Json
    {
        static readonly JavaScriptSerializer Ser = new JavaScriptSerializer { MaxJsonLength = int.MaxValue, RecursionLimit = 64 };

        public static string Write(object o) { return Ser.Serialize(o); }
        public static object Read(string s) { return Ser.DeserializeObject(s); }

        public static Dictionary<string, object> Dict(object o) { return o as Dictionary<string, object>; }
        public static string Str(object o) { return o == null ? "" : Convert.ToString(o); }

        public static string Get(Dictionary<string, object> d, string key)
        {
            object v;
            return d != null && d.TryGetValue(key, out v) ? Str(v) : "";
        }

        // Arrays come back as object[] / ArrayList; PowerShell collapses one-element arrays to objects. Normalise.
        public static List<object> List(object o)
        {
            var res = new List<object>();
            if (o == null) return res;
            if (o is string || o is IDictionary) { res.Add(o); return res; }
            var e = o as IEnumerable;
            if (e == null) { res.Add(o); return res; }
            foreach (object x in e) if (x != null) res.Add(x);
            return res;
        }
    }

    // Offline simulation so the UI can be tried (and screenshotted) without a tenant: PimActivator.exe --demo
    public sealed class DemoWorker : IWorker
    {
        class Role { public int Index; public string Name; public string Type; public DateTime? Until; }
        readonly List<Role> roles = new List<Role>();

        public event Action<string> Log;

        public DemoWorker(bool soon)
        {
            string[] dir = { "Application Administrator", "Cloud Application Administrator", "Exchange Administrator", "Global Reader",
                             "Intune Administrator", "Security Administrator", "SharePoint Administrator", "Teams Administrator", "User Administrator" };
            string[] grp = { "Azure-Subscription-Contributor (Member)", "Defender-Operators (Member)", "Entra-Break-Glass (Owner)", "SecurityAdministrator (Member)" };
            var all = new List<string>();
            foreach (string s in dir) all.Add(s + "|DirectoryRole");
            foreach (string s in grp) all.Add(s + "|Group");
            all.Sort(StringComparer.OrdinalIgnoreCase);
            int i = 1;
            foreach (string s in all)
            {
                string[] p = s.Split('|');
                roles.Add(new Role { Index = i++, Name = p[0], Type = p[1] });
            }
            roles.Find(r => r.Name == "Global Reader").Until = DateTime.Now.AddMinutes(soon ? 5.4 : 143);
            // test hooks: PIM_DEMO_SECONDS = seconds until Global Reader expires; PIM_DEMO_EXTEND_FAIL = 1 makes "extend" fail
            double secs;
            if (double.TryParse(Environment.GetEnvironmentVariable("PIM_DEMO_SECONDS") ?? "", System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out secs))
                roles.Find(r => r.Name == "Global Reader").Until = DateTime.Now.AddSeconds(secs);
        }

        static bool IsActive(Role r) { return r.Until.HasValue && r.Until.Value > DateTime.Now; }

        public Task<Dictionary<string, object>> Call(string cmd, Dictionary<string, object> args)
        {
            return Task.Run(delegate
            {
                Thread.Sleep(700);
                var ok = new Dictionary<string, object> { { "ok", true } };
                switch (cmd)
                {
                    case "init":
                        var h = Log; if (h != null) h("Demo mode: no connection to Microsoft Graph is made.");
                        Thread.Sleep(900);
                        ok["data"] = new Dictionary<string, object> { { "Status", "Success" }, { "Account", "adm.firstname.lastname@contoso.com" } };
                        break;
                    case "roles":
                        var rl = new List<object>();
                        foreach (Role r in roles)
                            rl.Add(new Dictionary<string, object> { { "Index", r.Index }, { "RoleName", r.Name }, { "PimType", r.Type }, { "IsActive", IsActive(r) } });
                        ok["data"] = rl;
                        break;
                    case "active":
                        var al = new List<object>();
                        foreach (Role r in roles)
                            if (IsActive(r))
                                al.Add(new Dictionary<string, object> { { "RoleName", r.Name }, { "PimType", r.Type },
                                    { "MinutesLeft", (int)(r.Until.Value - DateTime.Now).TotalMinutes },
                                    { "SecondsLeft", (int)(r.Until.Value - DateTime.Now).TotalSeconds } });
                        ok["data"] = al;
                        break;
                    case "activate":
                    case "extend":
                        bool extend = cmd == "extend";
                        int hours = Convert.ToInt32(args["hours"]);
                        var results = new List<object>();
                        foreach (string part in Json.Str(args["indices"]).Split(','))
                        {
                            int n;
                            if (!int.TryParse(part.Trim(), out n)) continue;
                            Role r = roles.Find(x => x.Index == n);
                            if (r == null || IsActive(r) != extend) continue;     // activate: inactive roles only; extend: active roles only
                            if (extend && Environment.GetEnvironmentVariable("PIM_DEMO_EXTEND_FAIL") == "1")
                                results.Add(new Dictionary<string, object> { { "Role", r.Name }, { "Status", "Failed" }, { "Error", "ExtensionNotAllowed" }, { "Reason", "Extension is not allowed by the role policy" } });
                            else if (extend && Environment.GetEnvironmentVariable("PIM_DEMO_EXTEND_SILENT") == "1")     // accepted, but the end time does not move
                                results.Add(new Dictionary<string, object> { { "Role", r.Name }, { "Status", "Success" }, { "Error", null }, { "Reason", null } });
                            else if (r.Name.StartsWith("Entra-Break-Glass"))
                                results.Add(new Dictionary<string, object> { { "Role", r.Name }, { "Status", "Failed" }, { "Error", "ApprovalRequired" }, { "Reason", "Requires approval from a PIM admin" } });
                            else
                            {
                                r.Until = DateTime.Now.AddHours(hours);
                                results.Add(new Dictionary<string, object> { { "Role", r.Name }, { "Status", "Success" }, { "Error", null }, { "Reason", null } });
                            }
                        }
                        ok["data"] = new Dictionary<string, object> { { "Results", results } };
                        break;
                }
                return ok;
            });
        }

        public void Dispose() { }
    }
}
