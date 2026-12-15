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
# Installs PIM Activator for the current user (no root needed):
#   sh install.sh            install into ~/.local
#   sh install.sh --no-check skip the check for PySide6
# Remove it again with: sh uninstall.sh
set -e

HERE="$(cd "$(dirname "$0")" && pwd)"
SRC="$(cd "$HERE/.." && pwd)"
PREFIX="${PIM_PREFIX:-$HOME/.local}"
APPDIR="$PREFIX/share/pim-activator"

if [ "$1" != "--no-check" ]; then
    if ! command -v python3 >/dev/null 2>&1; then
        echo "python3 is not installed. On CachyOS / Arch: sudo pacman -S python" >&2
        exit 1
    fi
    if ! python3 -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
        echo "PySide6 (Qt for Python) is missing. On CachyOS / Arch install it with:" >&2
        echo "    sudo pacman -S pyside6" >&2
        echo "(or, in a virtual environment: pip install PySide6)  Then run this script again." >&2
        exit 1
    fi
fi

echo "Installing to $APPDIR"
rm -rf "$APPDIR"
mkdir -p "$APPDIR" "$PREFIX/bin" "$PREFIX/share/applications"
cp -r "$SRC/pim_activator" "$APPDIR/"
find "$APPDIR" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true

# documents and images the app shows, next to the code
DATA="$APPDIR/pim_activator/data"
mkdir -p "$DATA"
cp "$SRC/docs/MANUAL.md" "$SRC/CHANGELOG.md" "$DATA/"
cp "$SRC/resources/logo.png" "$SRC/resources/logo-dark.png" "$SRC/resources/app-icon.png" "$DATA/"
cp "$SRC/VERSION" "$APPDIR/VERSION"

# launcher and desktop entry (absolute paths: a desktop launcher does not always have ~/.local/bin in its PATH)
sed "s#@APPDIR@#$APPDIR#" "$HERE/pim-activator" > "$PREFIX/bin/pim-activator"
chmod 755 "$PREFIX/bin/pim-activator"
sed "s#@EXEC@#$PREFIX/bin/pim-activator#" "$HERE/pim-activator.desktop" > "$PREFIX/share/applications/pim-activator.desktop"

# icons for every size
for f in "$SRC"/resources/icons/pim-activator-*.png; do
    size="${f##*-}"; size="${size%.png}"
    dir="$PREFIX/share/icons/hicolor/${size}x${size}/apps"
    mkdir -p "$dir"
    cp "$f" "$dir/pim-activator.png"
done

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$PREFIX/share/applications" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$PREFIX/share/icons/hicolor" >/dev/null 2>&1 || true
command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 >/dev/null 2>&1 || true

echo "Done. Start it from the application menu (Utilities > PIM Activator) or run: $PREFIX/bin/pim-activator"
case ":$PATH:" in
    *":$PREFIX/bin:"*) ;;
    *) echo "Note: $PREFIX/bin is not in your PATH; use the full path above, or add it to your shell profile." ;;
esac
