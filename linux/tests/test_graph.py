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
"""The Graph client against a fake Microsoft sign-in and Graph server (nothing leaves this machine)."""
import base64
import hashlib
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import unittest
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pim_activator import graph      # noqa: E402


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class FakeMicrosoft(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.base = "http://127.0.0.1:%d" % self.server_address[1]
        self.token_requests, self.posts, self.gets = [], [], []
        self.fail_posts = {}          # role id / group id -> (status, error message)
        self.request_status = None    # status field of the created request (None: omitted)
        self.reject_once = False      # answer the next GET with 401 once

    def start(self):
        threading.Thread(target=self.serve_forever, daemon=True).start()


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode()
        srv = self.server
        if "/oauth2/v2.0/token" in self.path:
            form = {k: v[0] for k, v in urllib.parse.parse_qs(raw).items()}
            srv.token_requests.append(form)
            n = len(srv.token_requests)
            return self._json({"access_token": "tok%d" % n, "refresh_token": "refresh%d" % n, "expires_in": 3600})
        body = json.loads(raw)
        srv.posts.append((self.path, body, self.headers.get("Authorization")))
        key = body.get("roleDefinitionId") or body.get("groupId")
        if key in srv.fail_posts:
            status, message = srv.fail_posts[key]
            return self._json({"error": {"code": "x", "message": message}}, status)
        reply = {"id": "req-1"}
        if srv.request_status:
            reply["status"] = srv.request_status
        self._json(reply, 201)

    def do_GET(self):
        srv = self.server
        srv.gets.append(self.path)
        if srv.reject_once:
            srv.reject_once = False
            return self._json({"error": {"message": "expired"}}, 401)
        path = urllib.parse.urlparse(self.path).path
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        now = datetime.now(timezone.utc)

        if path == "/me":
            return self._json({"id": "pid-1", "userPrincipalName": "adm.test@contoso.com"})
        if path == "/roleManagement/directory/roleDefinitions":
            if "skip" in " ".join(query):                                        # second page
                return self._json({"value": [{"id": "d3", "displayName": "User Administrator"}]})
            return self._json({"value": [{"id": "d1", "displayName": "Global Reader"},
                                         {"id": "d2", "displayName": "Security Reader"}],
                               "@odata.nextLink": srv.base + "/roleManagement/directory/roleDefinitions?$skip=2"})
        if path == "/roleManagement/directory/roleEligibilityScheduleInstances":
            return self._json({"value": [
                {"roleDefinitionId": "d1", "directoryScopeId": "/"}, {"roleDefinitionId": "d2", "directoryScopeId": "/"},
                {"roleDefinitionId": "d3", "directoryScopeId": "/"}, {"roleDefinitionId": "d1", "directoryScopeId": "/"}]})
        if path == "/roleManagement/directory/roleAssignmentScheduleInstances":
            return self._json({"value": [
                {"roleDefinitionId": "d1", "endDateTime": iso(now + timedelta(hours=2))},
                {"roleDefinitionId": "d2", "endDateTime": iso(now - timedelta(minutes=5))}]})   # already expired
        if path == "/identityGovernance/privilegedAccess/group/eligibilityScheduleInstances":
            return self._json({"value": [{"groupId": "g1", "accessId": "member"}, {"groupId": "g2", "accessId": "owner"}]})
        if path == "/identityGovernance/privilegedAccess/group/assignmentScheduleInstances":
            return self._json({"value": [{"groupId": "g1", "accessId": "member", "endDateTime": iso(now + timedelta(hours=1))}]})
        m = re.fullmatch(r"/groups/(\w+)", path)
        if m:
            return self._json({"displayName": {"g1": "AIAdmin", "g2": "Workplace"}[m.group(1)]})
        self._json({"error": {"message": "not found: " + path}}, 404)


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.srv = FakeMicrosoft()
        self.srv.start()
        os.environ["PIM_LOGIN_BASE"] = self.srv.base
        os.environ["PIM_GRAPH_BASE"] = self.srv.base
        os.environ["PIM_CLIENT_ID"] = "00000000-1111-2222-3333-444444444444"     # there is no built-in client id
        self.client = graph.GraphClient()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        os.environ.pop("PIM_LOGIN_BASE", None)
        os.environ.pop("PIM_GRAPH_BASE", None)
        os.environ.pop("PIM_CLIENT_ID", None)

    def sign_in(self):
        """Plays the browser: opens the authorize URL by following it as the identity provider would."""
        seen = {}

        def browser(url):
            seen["url"] = url
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
            seen["query"] = q

            def redirect():
                target = "%s/?%s" % (q["redirect_uri"], urllib.parse.urlencode({"code": "the-code", "state": q["state"]}))
                urllib.request.urlopen(target.replace("localhost", "127.0.0.1"), timeout=10).read()
            threading.Thread(target=redirect, daemon=True).start()

        self.client.auth.sign_in(open_browser=browser)
        return seen

    def test_sign_in_uses_pkce_and_the_registered_app(self):
        seen = self.sign_in()
        q = seen["query"]
        self.assertTrue(seen["url"].startswith(self.srv.base + "/" + graph.tenant_id() + "/oauth2/v2.0/authorize"))
        self.assertEqual(q["client_id"], graph.client_id())
        self.assertEqual(q["response_type"], "code")
        self.assertEqual(q["code_challenge_method"], "S256")
        self.assertTrue(re.fullmatch(r"http://localhost:\d+", q["redirect_uri"]))
        for scope in graph.SCOPES:
            self.assertIn("https://graph.microsoft.com/" + scope, q["scope"])
        self.assertIn("offline_access", q["scope"])
        token_req = self.srv.token_requests[0]
        self.assertEqual(token_req["grant_type"], "authorization_code")
        self.assertEqual(token_req["code"], "the-code")
        self.assertEqual(token_req["redirect_uri"], q["redirect_uri"])
        challenge = base64.urlsafe_b64encode(hashlib.sha256(token_req["code_verifier"].encode()).digest()).rstrip(b"=").decode()
        self.assertEqual(challenge, q["code_challenge"])           # the verifier matches the challenge that was sent

    def test_sign_in_rejects_a_wrong_state(self):
        def browser(url):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
            threading.Thread(target=lambda: urllib.request.urlopen(q["redirect_uri"].replace("localhost", "127.0.0.1") + "/?code=x&state=WRONG", timeout=10).read(),
                             daemon=True).start()
        with self.assertRaises(graph.GraphError) as cm:
            self.client.auth.sign_in(open_browser=browser)
        self.assertIn("did not match", str(cm.exception))

    def test_sign_in_reports_an_error_from_microsoft(self):
        def browser(url):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
            err = urllib.parse.urlencode({"error": "access_denied", "error_description": "AADSTS65004: declined"})
            threading.Thread(target=lambda: urllib.request.urlopen(q["redirect_uri"].replace("localhost", "127.0.0.1") + "/?" + err, timeout=10).read(), daemon=True).start()
        with self.assertRaises(graph.GraphError) as cm:
            self.client.auth.sign_in(open_browser=browser)
        self.assertIn("AADSTS65004", str(cm.exception))

    def test_roles_are_merged_sorted_and_deduplicated(self):
        self.sign_in()
        self.client.principal_id = "pid-1"
        roles, warnings = self.client.load_roles()
        self.assertEqual(warnings, [])
        self.assertEqual([r.name for r in roles],
                         ["AIAdmin (Member)", "Global Reader", "Security Reader", "User Administrator", "Workplace (Owner)"])
        self.assertEqual([r.index for r in roles], [1, 2, 3, 4, 5])
        by = {r.name: r for r in roles}
        self.assertTrue(by["Global Reader"].active)
        self.assertFalse(by["Security Reader"].active)                  # its assignment had expired
        self.assertTrue(by["AIAdmin (Member)"].active)
        self.assertFalse(by["Workplace (Owner)"].active)
        self.assertAlmostEqual((by["Global Reader"].until - datetime.now()).total_seconds(), 7200, delta=60)
        self.assertEqual(by["AIAdmin (Member)"].kind, "Group")
        self.assertEqual(by["User Administrator"].kind, "DirectoryRole")   # came from the second page of definitions
        self.assertTrue(any("filter" in g for g in self.srv.gets))

    def test_sign_in_returns_the_account_and_the_link_is_offered(self):
        links = []

        def browser(url):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
            threading.Thread(target=lambda: urllib.request.urlopen(
                ("%s/?code=c&state=%s" % (q["redirect_uri"], q["state"])).replace("localhost", "127.0.0.1"), timeout=10).read(), daemon=True).start()

        account = self.client.sign_in(on_url=links.append, open_browser=browser)
        self.assertEqual(account, "adm.test@contoso.com")
        self.assertEqual(self.client.principal_id, "pid-1")
        self.assertEqual(len(links), 1)                       # the interface can show this link if no browser opens
        self.assertTrue(links[0].startswith(self.srv.base))

    def test_activation_requests(self):
        self.sign_in()
        self.client.principal_id = "pid-1"
        roles, _ = self.client.load_roles()
        by = {r.name: r for r in roles}
        res = self.client.activate([by["Security Reader"], by["Workplace (Owner)"]], 2, "Admin work", "12345", "Ticketsystem")
        self.assertEqual([r["status"] for r in res], ["Success", "Success"])
        (p1, b1, auth1), (p2, b2, _) = self.srv.posts
        self.assertEqual(p1, "/roleManagement/directory/roleAssignmentScheduleRequests")
        self.assertEqual(b1["action"], "selfActivate")
        self.assertEqual((b1["roleDefinitionId"], b1["directoryScopeId"], b1["principalId"]), ("d2", "/", "pid-1"))
        self.assertEqual(b1["scheduleInfo"]["expiration"], {"type": "afterDuration", "duration": "PT2H"})
        self.assertEqual(b1["ticketInfo"], {"ticketNumber": "12345", "ticketSystem": "Ticketsystem"})
        self.assertEqual(b1["justification"], "Admin work")
        self.assertTrue(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", b1["scheduleInfo"]["startDateTime"]))
        self.assertTrue(auth1.startswith("Bearer tok"))
        self.assertEqual(p2, "/identityGovernance/privilegedAccess/group/assignmentScheduleRequests")
        self.assertEqual((b2["groupId"], b2["accessId"], b2["action"]), ("g2", "owner", "selfActivate"))

    def test_extend_and_no_ticket(self):
        self.sign_in()
        self.client.principal_id = "pid-1"
        roles, _ = self.client.load_roles()
        gr = [r for r in roles if r.name == "Global Reader"]
        self.client.activate(gr, 1, "x", "", "", extend=True)
        body = self.srv.posts[0][1]
        self.assertEqual(body["action"], "selfExtend")
        self.assertEqual(body["scheduleInfo"]["expiration"]["duration"], "PT1H")
        self.assertNotIn("ticketInfo", body)

    def test_an_extension_that_is_accepted_but_refused_is_a_failure(self):
        self.sign_in()
        self.client.principal_id = "pid-1"
        roles, _ = self.client.load_roles()
        gr = [r for r in roles if r.name == "Global Reader"]
        for status, ok in (("Provisioned", True), ("Granted", True), ("Denied", False), ("Failed", False),
                           ("PendingApproval", False)):
            self.srv.request_status = status
            res = self.client.activate(gr, 1, "x", "", "", extend=True)
            self.assertEqual(res[0]["status"], "Success" if ok else "Failed", status)
        self.srv.request_status = "Denied"                      # an activation is not judged by this (unchanged behaviour)
        self.assertEqual(self.client.activate(gr, 1, "x")[0]["status"], "Success")

    def test_failures_get_the_friendly_reason(self):
        self.sign_in()
        self.client.principal_id = "pid-1"
        roles, _ = self.client.load_roles()
        by = {r.name: r for r in roles}
        self.srv.fail_posts = {"d2": (400, "RoleAssignmentExists: x"), "g2": (400, "Policy: ApprovalRequired"),
                               "d3": (400, "TicketingRule failed"), "d1": (400, "something unexpected")}
        res = self.client.activate([by["Security Reader"], by["Workplace (Owner)"], by["User Administrator"],
                                    by["Global Reader"]], 4, "x")
        self.assertEqual([r["status"] for r in res], ["Failed"] * 4)
        self.assertIn("Already assigned", res[0]["reason"])
        self.assertEqual(res[1]["reason"], "Requires approval from a PIM admin")
        self.assertEqual(res[2]["reason"], "Ticket number required by policy")
        self.assertIsNone(res[3]["reason"])
        self.assertIn("something unexpected", res[3]["error"])

    def test_an_expired_token_is_refreshed_once(self):
        self.sign_in()
        self.client.principal_id = "pid-1"
        self.srv.reject_once = True
        roles, _ = self.client.load_roles()
        self.assertEqual(len(roles), 5)
        grants = [t["grant_type"] for t in self.srv.token_requests]
        self.assertEqual(grants, ["authorization_code", "refresh_token"])
        self.assertEqual(self.srv.token_requests[1]["refresh_token"], "refresh1")

    def test_friendly_reasons(self):
        self.assertIn("MFA", graph.friendly_reason("MfaRule"))
        self.assertIn("exceeds", graph.friendly_reason("ExpirationRule"))
        self.assertIn("Justification", graph.friendly_reason("JustificationRule"))
        self.assertIsNone(graph.friendly_reason("other"))


if __name__ == "__main__":
    unittest.main()
