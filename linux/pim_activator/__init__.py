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
"""PIM Activator, Linux edition (CachyOS / Arch). Same features as the Windows edition.

The macOS edition runs this same code (a copy in ../macos): its version number comes from data/VERSION (made by the macOS build)
or from the VERSION file next to the package, which is how a macOS source folder shows 1.0.x of its own.
"""
import os

VERSION = "1.0.9"          # keep in sync with ../VERSION (a test checks it)
APP_NAME = "PIM Activator"

_HERE = os.path.dirname(os.path.abspath(__file__))
for _path in (os.path.join(_HERE, "data", "VERSION"), os.path.join(os.path.dirname(_HERE), "VERSION")):
    try:
        with open(_path, encoding="utf-8") as _f:
            VERSION = _f.read().strip() or VERSION
        break
    except OSError:
        continue
