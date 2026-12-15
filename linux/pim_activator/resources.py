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
"""Finds the logos, icons and documents, whether run from the source folder or installed (/usr/share/...)."""
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)                       # the linux/ folder when run from the source tree
_SEARCH = [
    os.path.join(_HERE, "data"),
    os.path.join(_ROOT, "resources"),
    os.path.join(_ROOT, "resources", "icons"),
    os.path.join(_ROOT, "docs"),
    _ROOT,
    "/usr/share/pim-activator",
]


def find(name):
    """Full path of a resource file, or None."""
    for folder in _SEARCH:
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate):
            return candidate
    return None


def read_text(name, default=""):
    path = find(name)
    if not path:
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return default
