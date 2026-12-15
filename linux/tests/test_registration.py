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
"""The app registration (client id, tenant id) can be replaced without changing the code."""
import json
import os
import tempfile
import unittest
from unittest import mock

from pim_activator import graph


class RegistrationTest(unittest.TestCase):
    def test_default_when_nothing_is_set(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PIM_CONFIG_DIR": d, "PIM_CLIENT_ID": "", "PIM_TENANT_ID": ""}):
            self.assertEqual(graph._registration("PIM_CLIENT_ID", "clientId", "default"), "default")

    def test_environment_wins_over_file(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "registration.json"), "w", encoding="utf-8") as f:
                json.dump({"clientId": "from-file"}, f)
            with mock.patch.dict(os.environ, {"PIM_CONFIG_DIR": d, "PIM_CLIENT_ID": "from-env"}):
                self.assertEqual(graph._registration("PIM_CLIENT_ID", "clientId", "default"), "from-env")
            with mock.patch.dict(os.environ, {"PIM_CONFIG_DIR": d, "PIM_CLIENT_ID": ""}):
                self.assertEqual(graph._registration("PIM_CLIENT_ID", "clientId", "default"), "from-file")

    def test_broken_file_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "registration.json"), "w", encoding="utf-8") as f:
                f.write("{not json")
            with mock.patch.dict(os.environ, {"PIM_CONFIG_DIR": d, "PIM_CLIENT_ID": ""}):
                self.assertEqual(graph._registration("PIM_CLIENT_ID", "clientId", "default"), "default")


class FirstRunTest(unittest.TestCase):
    def test_no_client_id_by_default_and_tenant_is_organizations(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PIM_CONFIG_DIR": d, "PIM_CLIENT_ID": "", "PIM_TENANT_ID": ""}):
            self.assertEqual(graph.client_id(), "")
            self.assertEqual(graph.tenant_id(), "organizations")

    def test_sign_in_without_client_id_explains_what_to_do(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PIM_CONFIG_DIR": d, "PIM_CLIENT_ID": ""}):
            with self.assertRaises(graph.GraphError) as cm:
                graph.GraphAuth().sign_in(open_browser=lambda url: None)
            self.assertIn("client ID", str(cm.exception))

    def test_saved_client_id_is_used_and_other_keys_are_kept(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"PIM_CONFIG_DIR": d, "PIM_CLIENT_ID": "", "PIM_TENANT_ID": ""}):
            with open(os.path.join(d, "registration.json"), "w", encoding="utf-8") as f:
                json.dump({"tenantId": "contoso.onmicrosoft.com"}, f)
            graph.save_client_id(" 12345678-1234-1234-1234-123456789abc ")
            self.assertEqual(graph.client_id(), "12345678-1234-1234-1234-123456789abc")
            self.assertEqual(graph.tenant_id(), "contoso.onmicrosoft.com")

    def test_guid_check(self):
        self.assertTrue(graph.GUID_RE.match("12345678-1234-1234-1234-123456789abc"))
        self.assertFalse(graph.GUID_RE.match("not-a-guid"))


if __name__ == "__main__":
    unittest.main()
