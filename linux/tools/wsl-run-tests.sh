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
# Runs the unit tests and the real-Qt check inside the Arch WSL (after wsl-test-setup.sh):
#   wsl -d archlinux -u root -- sh <repo>/linux/tools/wsl-run-tests.sh
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
export XDG_RUNTIME_DIR="/tmp/runtime-$(id -u)"
mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
echo "== unit tests (real Python $(python --version 2>&1 | cut -d' ' -f2))"
python -m unittest discover -s tests -t . 2>&1 | tail -15
echo
echo "== real Qt window check (offscreen)"
python tools/qt_check.py "$@"
