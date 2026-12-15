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
# Maintainers only: refreshes the copy of the Python code and the images in this folder from the Linux edition
# (../linux). Only works inside the full repository. Run it after every change in linux/pim_activator, then run the tests.
set -e
MAC="$(cd "$(dirname "$0")/.." && pwd)"
LINUX="$(cd "$MAC/../linux" && pwd)"
rm -rf "$MAC/pim_activator"
cp -R "$LINUX/pim_activator" "$MAC/pim_activator"
find "$MAC/pim_activator" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
rm -rf "$MAC/pim_activator/data"
mkdir -p "$MAC/resources/icons"
cp "$LINUX/resources/logo.png" "$LINUX/resources/logo-dark.png" "$LINUX/resources/app-icon.png" "$MAC/resources/"
for s in 16 32 64 128 256 512; do cp "$LINUX/resources/icons/pim-activator-$s.png" "$MAC/resources/icons/"; done
echo "Copied the code and images from $LINUX"
