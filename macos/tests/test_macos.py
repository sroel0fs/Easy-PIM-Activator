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
"""Checks for the macOS edition that can run anywhere: versions and docs agree, the shared code has the macOS parts right.
(The app itself can only be built and run on a Mac.)"""
import glob
import os
import re
import subprocess
import sys
import unittest
from unittest import mock

MAC = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, MAC)

from pim_activator import notify, settings   # noqa: E402


def read(*parts):
    with open(os.path.join(MAC, *parts), "r", encoding="utf-8", newline="") as f:
        return f.read()


class MacOsEditionTests(unittest.TestCase):
    def setUp(self):
        self.version = read("VERSION").strip()

    def test_versions_and_docs_agree(self):
        self.assertRegex(self.version, r"^\d+\.\d+\.\d+$")
        self.assertIn("Manual version %s (belongs to app version %s)" % (self.version, self.version), read("docs", "MANUAL.md"))
        self.assertIn("## [%s]" % self.version, read("CHANGELOG.md"))
        guide = read("docs", "INSTALL.md")
        self.assertIn("Guide for version %s (belongs to app version %s)" % (self.version, self.version), guide)
        self.assertIn("PIM-Activator-%s-macos-arm64.dmg" % self.version, guide)
        self.assertIn("PIM Activator %s" % self.version, guide)
        self.assertNotRegex(guide, r"Activator-(?!%s)\d+\.\d+\.\d+-macos" % re.escape(self.version))
        for needle in ("login.microsoftonline.com", "graph.microsoft.com", "shasum -a 256", "build-app.sh", "xattr -dr",
                       "notarytool", "--demo"):
            self.assertIn(needle, guide)

    def test_build_script_uses_the_version_file_and_the_shared_code(self):
        script = read("packaging", "build-app.sh")
        self.assertTrue(script.startswith("#!/bin/sh\n"))
        for needle in ('MAC/VERSION', 'CODE="$MAC"', "--windowed", "io.github.pim-activator",
                       "iconutil", "hdiutil", "codesign", "shasum -a 256", "$DATA:pim_activator/data"):
            self.assertIn(needle, script)
        for icon in ("16", "32", "64", "128", "256", "512"):
            self.assertTrue(os.path.isfile(os.path.join(MAC, "resources", "icons", "pim-activator-%s.png" % icon)))

    @unittest.skipUnless(os.path.isdir(os.path.join(MAC, "..", "linux", "pim_activator")), "only inside the full repository")
    def test_the_copy_of_the_code_is_the_same_as_the_linux_code(self):
        linux = os.path.join(MAC, "..", "linux")
        pairs = [("pim_activator", n) for n in os.listdir(os.path.join(linux, "pim_activator")) if n.endswith(".py")]
        pairs += [("resources", n) for n in ("logo.png", "logo-dark.png", "app-icon.png")]
        pairs += [(os.path.join("resources", "icons"), "pim-activator-%s.png" % s) for s in (16, 32, 64, 128, 256, 512)]
        for folder, name in pairs:
            with open(os.path.join(MAC, folder, name), "rb") as a, open(os.path.join(linux, folder, name), "rb") as b:
                self.assertEqual(a.read(), b.read(), "%s differs: run packaging/sync-code.sh" % os.path.join(folder, name))

    def test_the_app_shows_the_macos_version(self):
        import pim_activator
        self.assertEqual(pim_activator.VERSION, self.version)

    def test_scripts_parse_and_use_unix_line_endings(self):
        files = [os.path.join(MAC, "run.sh"), os.path.join(MAC, "packaging", "build-app.sh"), os.path.join(MAC, "packaging", "sync-code.sh")]
        files += glob.glob(os.path.join(MAC, "docs", "*.md")) + glob.glob(os.path.join(MAC, "packaging", "*.py"))
        for path in files:
            with open(path, "rb") as f:
                self.assertNotIn(b"\r", f.read(), path)
        for path in files[:3]:
            self.assertTrue(read(os.path.relpath(path, MAC)).startswith("#!/bin/sh\n"), path)
            try:
                r = subprocess.run(["sh", "-n", path], capture_output=True, text=True, timeout=20)
            except (OSError, subprocess.SubprocessError):
                continue                                   # no sh here (plain Windows): the Linux checks cover it
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_settings_live_in_application_support_on_a_mac(self):
        with mock.patch.dict(os.environ, {"PIM_CONFIG_DIR": ""}), mock.patch.object(sys, "platform", "darwin"):
            path = settings.config_dir()
        self.assertTrue(path.replace("\\", "/").endswith("Library/Application Support/PIM Activator"), path)

    def test_notification_command(self):
        cmd = notify.notify_command('Roles "A" \\ B', platform="darwin")
        self.assertEqual(cmd[0], "osascript")
        self.assertIn('display notification "Roles \\"A\\" \\\\ B"', cmd[2])      # quotes and backslash escaped
        self.assertEqual(notify.notify_command("hi", platform="linux")[0], "notify-send")

    def test_version_file_overrides_the_package_version(self):
        import importlib
        import pim_activator
        data = os.path.join(os.path.dirname(pim_activator.__file__), "data")
        self.assertFalse(os.path.exists(os.path.join(data, "VERSION")), "data/VERSION is only made by the macOS build")
        os.makedirs(data, exist_ok=True)
        path = os.path.join(data, "VERSION")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("9.9.9\n")
            self.assertEqual(importlib.reload(pim_activator).VERSION, "9.9.9")
        finally:
            os.remove(path)
            if not os.listdir(data):
                os.rmdir(data)
            importlib.reload(pim_activator)


if __name__ == "__main__":
    unittest.main()
