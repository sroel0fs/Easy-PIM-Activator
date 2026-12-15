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
# Builds the PKGBUILD for real in the Arch WSL, installs the package, starts the installed app offscreen, validates the
# desktop entry and removes the package again (run as root inside the distribution, after wsl-test-setup.sh):
#   wsl -d archlinux -u root -- sh <repo>/linux/tools/wsl-package-test.sh
set -e
SRC="$(cd "$(dirname "$0")/.." && pwd)"
pacman -S --noconfirm --needed base-devel desktop-file-utils >/dev/null 2>&1
id builder >/dev/null 2>&1 || useradd -m builder
rm -rf /home/builder/linux
cp -r "$SRC" /home/builder/linux
chown -R builder /home/builder/linux
echo "== makepkg"
su builder -c "cd /home/builder/linux/packaging && makepkg -f --noconfirm 2>&1 | tail -6"
echo "== install the package"
pacman -U --noconfirm /home/builder/linux/packaging/pim-activator-*.pkg.tar.* 2>&1 | tail -3
echo "== installed files"
pacman -Ql pim-activator | grep -v '/pim_activator/' | sed 's/^pim-activator //'
echo "== version of the installed app"
pim-activator --version
echo "== desktop entry"
desktop-file-validate /usr/share/applications/pim-activator.desktop && echo "desktop file valid"
echo "== start the installed app offscreen for 6 seconds"
export QT_QPA_PLATFORM=offscreen XDG_RUNTIME_DIR=/tmp/runtime-0 PIM_CONFIG_DIR=/tmp/pimcfg PYTHONDONTWRITEBYTECODE=1
mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
set +e
timeout 6 pim-activator --demo
echo "exit code $? (124 = it was still running when stopped = it started and stayed up)"
set -e
echo "== remove the package"
pacman -R --noconfirm pim-activator 2>&1 | tail -2
test ! -e /usr/bin/pim-activator && echo "removed cleanly"
