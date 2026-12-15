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
# Tests the deployment package from linux/dist the way a user would, in the Arch WSL (run as root, after build-package.sh):
#   wsl -d archlinux -u root -- sh <repo>/linux/tools/wsl-deploy-test.sh
# 1 checksums, 2 unpack + install as a normal user + start + uninstall, 3 the unit tests and the real-window check from the
# unpacked folder, 4 the Arch package installed and removed with pacman.
set -e
SRC="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(tr -d ' \r\n' < "$SRC/VERSION")"
NAME="pim-activator-$VERSION"
DEP=/tmp/deploy-test
rm -rf "$DEP" && mkdir -p "$DEP"
cp "$SRC/dist/$NAME-linux.tar.gz" "$SRC/dist/$NAME-linux.tar.gz.sha256" "$SRC/dist/$NAME-1-any.pkg.tar.zst" \
   "$SRC/dist/$NAME-1-any.pkg.tar.zst.sha256" "$DEP/"
chmod -R a+rX "$DEP"

echo "== 1. checksums"
( cd "$DEP" && sha256sum -c "$NAME-linux.tar.gz.sha256" && sha256sum -c "$NAME-1-any.pkg.tar.zst.sha256" )

echo "== 2. unpack and install as a normal user (no root)"
id tester >/dev/null 2>&1 || useradd -m tester
rm -rf /home/tester/.local /home/tester/.config /home/tester/"$NAME"
cat > /tmp/as-tester.sh <<EOF
set -e
cd ~
tar xzf $DEP/$NAME-linux.tar.gz
cd $NAME
echo "--- top level of the package:"; ls
echo "--- executable flags:"; for f in install.sh uninstall.sh run.sh packaging/install.sh packaging/pim-activator; do test -x \$f && echo "ok  \$f"; done
echo "--- install:"; ./install.sh
echo "--- installed command:"; ~/.local/bin/pim-activator --version
echo "--- desktop entry:"; desktop-file-validate ~/.local/share/applications/pim-activator.desktop && echo valid
echo "--- start it offscreen for 6 seconds (demo):"
export QT_QPA_PLATFORM=offscreen XDG_RUNTIME_DIR=/tmp/runtime-tester PYTHONDONTWRITEBYTECODE=1 PIM_CONFIG_DIR=/tmp/pimcfg-tester
mkdir -p \$XDG_RUNTIME_DIR; chmod 700 \$XDG_RUNTIME_DIR
set +e; timeout 6 ~/.local/bin/pim-activator --demo 2>/dev/null; echo "exit code \$? (124 = it kept running)"; set -e
echo "--- unit tests from the unpacked package:"
python3 -m unittest discover -s tests -t . 2>&1 | tail -4
echo "--- real window check from the unpacked package:"
python3 tools/qt_check.py /tmp/qt-shots 2>&1 | grep -v "propagateSizeHints\|Failed to show notification" | tail -4
echo "--- uninstall with --purge:"; ./uninstall.sh --purge
test ! -e ~/.local/bin/pim-activator && test ! -d ~/.local/share/pim-activator && echo "user install removed"
EOF
su tester -c "sh /tmp/as-tester.sh"

echo "== 3. the Arch package with pacman"
pacman -U --noconfirm "$DEP/$NAME-1-any.pkg.tar.zst" 2>&1 | tail -2
pacman -Qi pim-activator | grep -E "^(Name|Version|Description|Depends On|Installed Size)"
pim-activator --version
pacman -R --noconfirm pim-activator 2>&1 | tail -1
test ! -e /usr/bin/pim-activator && echo "package removed cleanly"
echo "== all deployment checks done"
