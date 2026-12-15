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
"""Offline simulation (--demo): fake roles, no sign-in. Same interface as GraphClient.

Test hooks: PIM_DEMO_SECONDS = seconds until Global Reader expires; PIM_DEMO_EXTEND_FAIL=1 makes extending fail.
"""
import os
import time
from datetime import datetime, timedelta

from .graph import Role

_DIRECTORY = ["Application Administrator", "Cloud Application Administrator", "Exchange Administrator", "Global Reader",
              "Intune Administrator", "Security Administrator", "SharePoint Administrator", "Teams Administrator",
              "User Administrator"]
_GROUPS = ["Azure-Subscription-Contributor (Member)", "Defender-Operators (Member)", "Entra-Break-Glass (Owner)",
           "SecurityAdministrator (Member)"]


class DemoClient:
    def __init__(self, soon=False, delay=0.7):
        self.account = ""
        self.delay = delay
        self._state = {}          # role name -> until (naive local datetime)
        self._state["Global Reader"] = datetime.now() + timedelta(minutes=5.4 if soon else 143)
        try:
            self._state["Global Reader"] = datetime.now() + timedelta(seconds=float(os.environ["PIM_DEMO_SECONDS"]))
        except (KeyError, ValueError):
            pass

    def sign_in(self, on_url=None):
        time.sleep(self.delay + 0.9)
        self.account = "adm.firstname.lastname@contoso.com"
        return self.account

    def load_roles(self):
        time.sleep(self.delay)
        now = datetime.now()
        roles = []
        for name in _DIRECTORY:
            roles.append(Role(name, "DirectoryRole"))
        for name in _GROUPS:
            roles.append(Role(name, "Group"))
        roles.sort(key=lambda r: r.name.casefold())
        for i, r in enumerate(roles, 1):
            r.index = i
            until = self._state.get(r.name)
            if until and until > now:
                r.active, r.until = True, until
        return roles, []

    def activate(self, roles, hours, justification, ticket_number="", ticket_system="", extend=False):
        time.sleep(self.delay)
        now = datetime.now()
        results = []
        for r in roles:
            active = bool(self._state.get(r.name) and self._state[r.name] > now)
            if active != extend:
                continue
            if extend and os.environ.get("PIM_DEMO_EXTEND_FAIL") == "1":
                results.append({"role": r.name, "status": "Failed", "error": "ExtensionNotAllowed",
                                "reason": "Extension is not allowed by the role policy"})
            elif extend and os.environ.get("PIM_DEMO_EXTEND_SILENT") == "1":      # accepted, but the end time does not move
                results.append({"role": r.name, "status": "Success", "error": None, "reason": None})
            elif r.name.startswith("Entra-Break-Glass"):
                results.append({"role": r.name, "status": "Failed", "error": "ApprovalRequired",
                                "reason": "Requires approval from a PIM admin"})
            else:
                self._state[r.name] = now + timedelta(hours=hours)
                results.append({"role": r.name, "status": "Success", "error": None, "reason": None})
        return results
