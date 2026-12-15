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
"""Keeps the version numbers, docs and packaging files consistent (the rules in CLAUDE.md)."""
import glob
import os
import re
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

from pim_activator import VERSION   # noqa: E402


def read(*parts):
    with open(os.path.join(ROOT, *parts), "r", encoding="utf-8", newline="") as f:
        return f.read()


class PackagingTests(unittest.TestCase):
    def test_versions_agree_everywhere(self):
        self.assertEqual(read("VERSION").strip(), VERSION)
        self.assertEqual(re.search(r"^pkgver=(\S+)", read("packaging", "PKGBUILD"), re.M).group(1), VERSION)
        self.assertIn("Manual version %s (belongs to app version %s)" % (VERSION, VERSION), read("docs", "MANUAL.md"))
        self.assertIn("## [%s]" % VERSION, read("CHANGELOG.md"))

    def test_installation_guide_matches_the_version_and_the_package_names(self):
        guide = read("docs", "INSTALL.md")
        self.assertIn("Guide for version %s (belongs to app version %s)" % (VERSION, VERSION), guide)
        for name in ("pim-activator-%s-linux.tar.gz" % VERSION, "pim-activator-%s-1-any.pkg.tar.zst" % VERSION,
                     "PIM Activator %s" % VERSION):
            self.assertIn(name, guide)
        self.assertNotRegex(guide, r"pim-activator-(?!%s)\d+\.\d+\.\d+" % re.escape(VERSION))    # no other version
        for needle in ("login.microsoftonline.com", "graph.microsoft.com", "sha256sum -c", "makepkg -si", "pacman -U",
                       "repo-add", "pim-activator --demo", "sh install.sh", "uninstall"):
            self.assertIn(needle, guide)

    @unittest.skipUnless(os.path.isfile(os.path.join(ROOT, "tools", "build-package.sh")),
                         "the build script is not part of the deployment package")
    def test_build_script_checks_the_version_and_sets_modes(self):
        script = read("tools", "build-package.sh")
        self.assertTrue(script.startswith("#!/bin/sh\n"))
        self.assertIn("docs/INSTALL.md is not for version", script)
        self.assertIn("chmod 755", script)
        self.assertIn("sha256sum", script)

    def test_scripts_and_sources_use_unix_line_endings(self):
        files = (glob.glob(os.path.join(ROOT, "*.sh")) + glob.glob(os.path.join(ROOT, "packaging", "*")) +
                 glob.glob(os.path.join(ROOT, "pim_activator", "*.py")) + glob.glob(os.path.join(ROOT, "docs", "*.md")) +
                 glob.glob(os.path.join(ROOT, "tools", "*.sh")) + glob.glob(os.path.join(ROOT, "tools", "*.py")))
        files = [f for f in files if os.path.isfile(f)]
        self.assertTrue(files)
        for path in files:
            with open(path, "rb") as f:
                self.assertNotIn(b"\r", f.read(), path)          # CRLF breaks shell scripts on Linux

    def test_shell_scripts_have_a_shebang(self):
        for name in ("run.sh", os.path.join("packaging", "install.sh"), os.path.join("packaging", "uninstall.sh"),
                     os.path.join("packaging", "pim-activator")):
            self.assertTrue(read(name).startswith("#!/bin/sh\n"), name)

    def test_desktop_entry(self):
        text = read("packaging", "pim-activator.desktop")
        for key in ("Type=Application", "Name=PIM Activator", "Icon=pim-activator", "Exec=@EXEC@",
                    "StartupWMClass=pim-activator"):
            self.assertIn(key, text)

    def test_icons_and_images_exist(self):
        for size in (16, 22, 24, 32, 48, 64, 128, 256, 512):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "resources", "icons", "pim-activator-%d.png" % size)), size)
        for name in ("logo.png", "logo-dark.png", "app-icon.png"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "resources", name)), name)

    def test_documents_are_found_from_the_source_tree(self):
        from pim_activator import resources
        self.assertTrue(resources.find("MANUAL.md").endswith("MANUAL.md"))
        self.assertTrue(resources.find("CHANGELOG.md").endswith("CHANGELOG.md"))
        self.assertTrue(resources.find("logo-dark.png"))
        self.assertIn("Linux edition", resources.read_text("MANUAL.md"))


if __name__ == "__main__":
    unittest.main()
