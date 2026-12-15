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
"""The command that shows a desktop notification when the tray cannot (no Qt, so it can be tested without a screen)."""
import sys


def notify_command(text, app_name="PIM Activator", platform=None):
    if (platform or sys.platform) == "darwin":
        # AppleScript string: backslash and double quote have to be escaped
        safe = text.replace("\\", "\\\\").replace('"', '\\"')
        return ["osascript", "-e", 'display notification "%s" with title "%s"' % (safe, app_name)]
    return ["notify-send", "-a", app_name, app_name, text]
