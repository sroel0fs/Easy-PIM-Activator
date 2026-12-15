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
"""Microsoft Graph: sign-in (browser, authorization code + PKCE, redirect to http://localhost) and the PIM calls.

Same app registration, scopes and Graph calls as the Windows edition and the original Invoke-PimActivator.ps1 (3.2.0).
Standard library only (urllib, http.server), so nothing has to be installed for this part.

Test hooks: PIM_LOGIN_BASE and PIM_GRAPH_BASE point the sign-in and the API at a fake server.
"""
import base64
import hashlib
import html
import http.server
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timedelta, timezone

from . import settings



GUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def _registration_path():
    return os.path.join(settings.config_dir(), "registration.json")


def _registration(env_name, key, default=""):
    """App registration value: environment variable, else registration.json in the settings folder, else the default."""
    value = os.environ.get(env_name, "").strip()
    if not value:
        try:
            with open(_registration_path(), encoding="utf-8") as f:
                value = str(json.load(f).get(key, "")).strip()
        except (OSError, ValueError, AttributeError):
            value = ""
    return value or default


def client_id():
    """The Application (client) ID of the Entra app registration. There is no built-in one: the app asks for it once
    (stored in registration.json); PIM_CLIENT_ID overrides it."""
    return _registration("PIM_CLIENT_ID", "clientId")


def tenant_id():
    """Empty setting = 'organizations': whoever signs in decides the tenant (the app registration must be multi-tenant).
    A tenant id or domain in PIM_TENANT_ID / registration.json pins the sign-in to one tenant."""
    return _registration("PIM_TENANT_ID", "tenantId", "organizations")


def save_client_id(value):
    """Remembers the client ID in registration.json (other keys in the file are kept)."""
    data = {}
    try:
        with open(_registration_path(), encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["clientId"] = value.strip()
    os.makedirs(settings.config_dir(), exist_ok=True)
    with open(_registration_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


SCOPES = [
    "RoleEligibilitySchedule.Read.Directory",
    "RoleAssignmentSchedule.ReadWrite.Directory",
    "RoleManagement.ReadWrite.Directory",
    "PrivilegedEligibilitySchedule.Read.AzureADGroup",
    "PrivilegedAssignmentSchedule.ReadWrite.AzureADGroup",
    "Directory.Read.All",
]


def login_base():
    return os.environ.get("PIM_LOGIN_BASE", "https://login.microsoftonline.com").rstrip("/")


def graph_base():
    return os.environ.get("PIM_GRAPH_BASE", "https://graph.microsoft.com/v1.0").rstrip("/")


def scope_string():
    return "openid profile offline_access " + " ".join("https://graph.microsoft.com/" + s for s in SCOPES)


class GraphError(Exception):
    def __init__(self, message, body=""):
        super().__init__(message)
        self.body = body or ""


# the same categories as the PowerShell library
_REASONS = [
    ("RoleAssignmentExists", "Already assigned - may still be deactivating, try again in a few minutes"),
    ("TicketingRule", "Ticket number required by policy"),
    ("MfaRule", "MFA required - complete MFA prompt and retry"),
    ("ApprovalRequired", "Requires approval from a PIM admin"),
    ("ExpirationRule", "Requested duration exceeds policy maximum"),
    ("JustificationRule", "Justification does not meet policy requirements"),
]


def friendly_reason(text):
    for key, reason in _REASONS:
        if re.search(key, text or ""):
            return reason
    return None


class Role:
    """One eligible role: a directory role or a PIM-for-groups membership."""

    def __init__(self, name, kind, def_id=None, scope_id="/", group_id=None, access_id=None, active=False, until=None):
        self.index = 0
        self.name = name
        self.kind = kind                  # "DirectoryRole" or "Group"
        self.def_id = def_id
        self.scope_id = scope_id
        self.group_id = group_id
        self.access_id = access_id
        self.active = active
        self.until = until                # naive local datetime while active
        self.excluded = False             # set by the interface from the settings

    @property
    def is_group(self):
        return self.kind == "Group"

    def __repr__(self):
        return "Role(%r, %s, active=%s)" % (self.name, self.kind, self.active)


# ----------------------------------------------------------------------------------------------- sign-in
_DONE_PAGE = (
    "<!doctype html><meta charset=\"utf-8\"><title>{title}</title>"
    "<body style=\"margin:0;height:100vh;display:grid;place-items:center;background:#2B2C34;color:#F5F5F9;"
    "font-family:system-ui,sans-serif\"><div style=\"text-align:center\"><div style=\"width:64px;height:4px;"
    "margin:0 auto 22px;background:linear-gradient(90deg,#D21523,#FF3B4A,#FF2E93);border-radius:2px\"></div>"
    "<h2 style=\"margin:0 0 8px\">{head}</h2><p style=\"color:#A9AAB8;margin:0\">{text}</p></div>{script}</body>"
)


class _Callback(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" not in query and "error" not in query:           # e.g. the browser asking for a favicon
            self.send_response(404)
            self.end_headers()
            return
        self.server.result = {k: v[0] for k, v in query.items()}
        ok = "error" not in query
        page = _DONE_PAGE.format(
            title="PIM Activator - " + ("signed in" if ok else "sign-in failed"),
            head="Signed in" if ok else "Sign-in failed",
            text=("You can close this tab and go back to PIM Activator." if ok
                  else html.escape(query.get("error_description", query.get("error", [""]))[0])),
            script="<script>setTimeout(function(){window.close()},1500)</script>" if ok else "")
        body = page.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def _b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


class GraphAuth:
    def __init__(self):
        self.access = None
        self.refresh = None
        self.expires = 0.0                   # epoch seconds

    def sign_in(self, on_url=None, open_browser=None, timeout=300):
        if not client_id():
            raise GraphError("No client ID is set. Enter the Application (client) ID of your Entra app registration (or set PIM_CLIENT_ID).")
        open_browser = open_browser or webbrowser.open          # looked up now, so tests can replace it
        verifier = _b64url(secrets.token_bytes(48))
        challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
        state = _b64url(secrets.token_bytes(16))

        server = http.server.HTTPServer(("127.0.0.1", 0), _Callback)
        server.result = None
        server.timeout = 1
        redirect = "http://localhost:%d" % server.server_address[1]
        url = "%s/%s/oauth2/v2.0/authorize?%s" % (login_base(), tenant_id(), urllib.parse.urlencode({
            "client_id": client_id(), "response_type": "code", "response_mode": "query", "redirect_uri": redirect,
            "scope": scope_string(), "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
            "prompt": "select_account"}))
        try:
            if on_url:
                on_url(url)                 # so the interface can show the link if no browser opens
            try:
                open_browser(url)
            except Exception:
                pass
            deadline = time.time() + timeout
            while server.result is None:
                if time.time() > deadline:
                    raise GraphError("Sign-in timed out after 5 minutes. Press Sign in to try again.")
                server.handle_request()
        finally:
            server.server_close()

        result = server.result
        if "error" in result:
            raise GraphError("Sign-in failed: " + (result.get("error_description") or result["error"]))
        if result.get("state") != state:
            raise GraphError("Sign-in failed: the answer did not match the request.")
        self._token({"grant_type": "authorization_code", "code": result["code"], "redirect_uri": redirect,
                     "code_verifier": verifier})

    def _token(self, form):
        form = dict(form, client_id=client_id(), scope=scope_string())
        req = urllib.request.Request("%s/%s/oauth2/v2.0/token" % (login_base(), tenant_id()),
                                     data=urllib.parse.urlencode(form).encode("ascii"), method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                data = json.loads(e.read().decode("utf-8"))
            except ValueError:
                data = {}
            finally:
                e.close()
            raise GraphError("Sign-in failed: " + (data.get("error_description", e.reason or "error").splitlines() or [""])[0])
        except urllib.error.URLError as e:
            raise GraphError("Sign-in failed: " + str(e.reason))
        if "access_token" not in data:
            raise GraphError("Sign-in failed: no token in the answer.")
        self.access = data["access_token"]
        self.refresh = data.get("refresh_token", self.refresh)
        self.expires = time.time() + int(data.get("expires_in", 3600))

    def get_token(self):
        if not self.access:
            raise GraphError("Not signed in.")
        if time.time() > self.expires - 300:
            if not self.refresh:
                raise GraphError("Your sign-in expired. Press Sign in.")
            self._token({"grant_type": "refresh_token", "refresh_token": self.refresh})
        return self.access

    def force_refresh(self):
        self.expires = 0.0


# ----------------------------------------------------------------------------------------------- the API
def _parse_end(text):
    """Graph time (UTC, ISO) -> naive local datetime, or None."""
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone().replace(tzinfo=None)


class GraphClient:
    def __init__(self, auth=None):
        self.auth = auth or GraphAuth()
        self.principal_id = None
        self.account = ""

    # -- plumbing
    def _send(self, method, url, body=None):
        if not url.startswith("http"):
            url = graph_base() + url
        for attempt in (0, 1):
            headers = {"Authorization": "Bearer " + self.auth.get_token(), "Accept": "application/json"}
            data = None
            if body is not None:
                data = json.dumps(body).encode("utf-8")
                headers["Content-Type"] = "application/json"
            req = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    text = resp.read().decode("utf-8")
                return json.loads(text) if text.strip() else {}
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", "replace")
                e.close()
                if e.code == 401 and attempt == 0:
                    self.auth.force_refresh()
                    continue
                message = e.reason or "error"
                try:
                    message = json.loads(text).get("error", {}).get("message") or message
                except ValueError:
                    pass
                raise GraphError(message, text)
            except urllib.error.URLError as e:
                raise GraphError("Cannot reach Microsoft: %s" % e.reason)

    def _get_all(self, url):
        items = []
        while url:
            page = self._send("GET", url)
            items.extend(page.get("value", []))
            url = page.get("@odata.nextLink")
        return items

    @staticmethod
    def _filter(pid, extra=""):
        return "?$filter=" + urllib.parse.quote("principalId eq '%s'%s" % (pid, extra))

    # -- sign-in
    def sign_in(self, on_url=None, open_browser=None):
        self.auth.sign_in(on_url=on_url, open_browser=open_browser)
        me = self._send("GET", "/me?$select=id,userPrincipalName")
        self.principal_id = me.get("id")
        self.account = me.get("userPrincipalName", "")
        return self.account

    # -- roles
    def load_roles(self):
        """Returns (roles sorted by name with indexes, warnings)."""
        if not self.principal_id:
            raise GraphError("Not signed in.")
        pid = self.principal_id
        now = datetime.now()
        roles, warnings, seen = [], [], set()

        try:                                                    # directory roles
            defs = {d["id"]: d.get("displayName", d["id"]) for d in
                    self._get_all("/roleManagement/directory/roleDefinitions?$select=id,displayName")}
            eligible = self._get_all("/roleManagement/directory/roleEligibilityScheduleInstances" + self._filter(pid))
            active = self._get_all("/roleManagement/directory/roleAssignmentScheduleInstances"
                                   + self._filter(pid, " and assignmentType eq 'Activated'"))
            until = {}
            for a in active:
                end = _parse_end(a.get("endDateTime"))
                if end is not None and end <= now:
                    continue
                far = end or now + timedelta(days=365)
                key = a.get("roleDefinitionId")
                if key not in until or far > until[key]:
                    until[key] = far
            for e in eligible:
                def_id = e.get("roleDefinitionId")
                scope = e.get("directoryScopeId") or "/"
                if ("dir", def_id, scope) in seen:
                    continue
                seen.add(("dir", def_id, scope))
                role = Role(defs.get(def_id, def_id), "DirectoryRole", def_id=def_id, scope_id=scope)
                if def_id in until:
                    role.active, role.until = True, until[def_id]
                roles.append(role)
        except GraphError as ex:
            warnings.append("Directory roles error: %s" % ex)

        try:                                                    # PIM for groups
            eligible = self._get_all("/identityGovernance/privilegedAccess/group/eligibilityScheduleInstances"
                                     + self._filter(pid))
            active = self._get_all("/identityGovernance/privilegedAccess/group/assignmentScheduleInstances"
                                   + self._filter(pid))
            until = {}
            for a in active:
                end = _parse_end(a.get("endDateTime"))
                if end is None or end <= now:
                    continue
                key = (a.get("groupId"), a.get("accessId"))
                if key not in until or end > until[key]:
                    until[key] = end
            names = {}
            for gid in sorted({e.get("groupId") for e in eligible if e.get("groupId")}):
                try:
                    names[gid] = self._send("GET", "/groups/%s?$select=displayName" % gid).get("displayName") or gid
                except GraphError:
                    names[gid] = gid
            for e in eligible:
                gid, access = e.get("groupId"), e.get("accessId")
                if ("grp", gid, access) in seen:
                    continue
                seen.add(("grp", gid, access))
                label = names.get(gid, gid) + (" (Member)" if access == "member" else " (Owner)")
                role = Role(label, "Group", group_id=gid, access_id=access)
                if (gid, access) in until:
                    role.active, role.until = True, until[(gid, access)]
                roles.append(role)
        except GraphError as ex:
            warnings.append("PIM groups error: %s" % ex)

        roles.sort(key=lambda r: r.name.casefold())
        for i, r in enumerate(roles, 1):
            r.index = i
        return roles, warnings

    # -- activation / extension
    def activate(self, roles, hours, justification, ticket_number="", ticket_system="", extend=False):
        """selfActivate (extend=False: roles that are not active) or selfExtend (extend=True: roles that are active).
        One result per role: {"role", "status": "Success"|"Failed", "error", "reason"}."""
        if not self.principal_id:
            raise GraphError("Not signed in.")
        results = []
        for role in roles:
            body = {
                "action": "selfExtend" if extend else "selfActivate",
                "principalId": self.principal_id,
                "justification": justification,
                "scheduleInfo": {
                    "startDateTime": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "expiration": {"type": "afterDuration", "duration": "PT%dH" % hours},
                },
            }
            if ticket_number:
                ticket = {"ticketNumber": ticket_number}
                if ticket_system:
                    ticket["ticketSystem"] = ticket_system
                body["ticketInfo"] = ticket
            if role.is_group:
                body.update(groupId=role.group_id, accessId=role.access_id)
                url = "/identityGovernance/privilegedAccess/group/assignmentScheduleRequests"
            else:
                body.update(roleDefinitionId=role.def_id, directoryScopeId=role.scope_id)
                url = "/roleManagement/directory/roleAssignmentScheduleRequests"
            try:
                made = self._send("POST", url, body)
                status = made.get("status", "") if isinstance(made, dict) else ""
                if extend and status in ("Denied", "Failed", "Canceled", "Revoked", "PendingApproval"):
                    # Entra accepted the request (HTTP 201) but did not extend the role: report it as failed
                    results.append({"role": role.name, "status": "Failed", "error": "Extension status: " + status,
                                    "reason": "Extension needs approval" if status == "PendingApproval"
                                    else "Extension was refused (%s)" % status})
                else:
                    results.append({"role": role.name, "status": "Success", "error": None, "reason": None})
            except GraphError as ex:
                results.append({"role": role.name, "status": "Failed", "error": str(ex),
                                "reason": friendly_reason(str(ex) + " " + ex.body)})
        return results
