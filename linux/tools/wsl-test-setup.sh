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
# Prepares an Arch Linux in WSL for testing the Linux edition (run as root inside the distribution):
#   wsl -d archlinux -u root -- sh <repo>/linux/tools/wsl-test-setup.sh
# Installs Python, PySide6 (Qt for Python), a font and libnotify, then prints the versions.
set -e
pacman-key --init >/dev/null 2>&1 || true
pacman-key --populate archlinux >/dev/null 2>&1 || true
pacman -Sy --noconfirm archlinux-keyring 2>&1 | tail -2
pacman -Syu --noconfirm 2>&1 | tail -3
pacman -S --noconfirm --needed python pyside6 ttf-dejavu libnotify base-devel desktop-file-utils 2>&1 | tail -6
python --version
python -c 'import PySide6; print("PySide6", PySide6.__version__)'
