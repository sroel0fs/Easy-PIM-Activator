#!/bin/sh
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
# Removes what install.sh installed. Your settings (~/.config/pim-activator) are kept unless you add --purge.
PREFIX="${PIM_PREFIX:-$HOME/.local}"
rm -rf "$PREFIX/share/pim-activator"
rm -f "$PREFIX/bin/pim-activator" "$PREFIX/share/applications/pim-activator.desktop"
for f in "$PREFIX"/share/icons/hicolor/*/apps/pim-activator.png; do rm -f "$f"; done
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$PREFIX/share/applications" >/dev/null 2>&1 || true
if [ "$1" = "--purge" ]; then
    rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/pim-activator"
    echo "Settings removed too."
fi
echo "PIM Activator removed."
