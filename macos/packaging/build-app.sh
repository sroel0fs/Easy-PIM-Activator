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
# Builds "PIM Activator.app" and a .dmg. Run it ON A MAC (PyInstaller cannot build a macOS app on Windows or Linux):
#   sh packaging/build-app.sh            (from the macos folder)
# Needs: macOS 12 or newer, Python 3.9+ (python3), internet access for pip. The result is in dist/.
# The app is only ad-hoc signed (it runs, but Gatekeeper asks on the first start): see docs/INSTALL.md for signing/notarizing.
set -e

if [ "$(uname -s)" != "Darwin" ]; then
    echo "This script has to run on macOS." >&2
    exit 1
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
MAC="$(cd "$HERE/.." && pwd)"
CODE="$MAC"                                     # pim_activator/ and resources/ are copies of the Linux edition (see sync-code.sh)
VERSION="$(tr -d '[:space:]' < "$MAC/VERSION")"
APP="PIM Activator"
ARCH="$(uname -m)"                             # arm64 (Apple Silicon) or x86_64 (Intel)
BUILD="$MAC/build"
DIST="$MAC/dist"

if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 is not installed. Install it from python.org or with: xcode-select --install" >&2
    exit 1
fi

echo "== Building $APP $VERSION ($ARCH)"
rm -rf "$BUILD" "$DIST"
mkdir -p "$BUILD" "$DIST"

# clean virtual environment, so the app does not pick up random packages
python3 -m venv "$BUILD/venv"
"$BUILD/venv/bin/pip" install --quiet --upgrade pip
"$BUILD/venv/bin/pip" install --quiet PySide6 pyinstaller

# the documents and images the app shows (the macOS manual and changelog, not the Linux ones)
DATA="$BUILD/data"
mkdir -p "$DATA"
cp "$MAC/docs/MANUAL.md" "$MAC/CHANGELOG.md" "$DATA/"
cp "$CODE/resources/logo.png" "$CODE/resources/logo-dark.png" "$CODE/resources/app-icon.png" "$DATA/"
cp "$MAC/VERSION" "$DATA/VERSION"

# the icon: an .icns made from the PNG sizes
ICONSET="$BUILD/app.iconset"
mkdir -p "$ICONSET"
R="$CODE/resources/icons"
cp "$R/pim-activator-16.png"  "$ICONSET/icon_16x16.png"
cp "$R/pim-activator-32.png"  "$ICONSET/icon_16x16@2x.png"
cp "$R/pim-activator-32.png"  "$ICONSET/icon_32x32.png"
cp "$R/pim-activator-64.png"  "$ICONSET/icon_32x32@2x.png"
cp "$R/pim-activator-128.png" "$ICONSET/icon_128x128.png"
cp "$R/pim-activator-256.png" "$ICONSET/icon_128x128@2x.png"
cp "$R/pim-activator-256.png" "$ICONSET/icon_256x256.png"
cp "$R/pim-activator-512.png" "$ICONSET/icon_256x256@2x.png"
cp "$R/pim-activator-512.png" "$ICONSET/icon_512x512.png"
iconutil -c icns "$ICONSET" -o "$BUILD/app.icns"

cd "$BUILD"
"$BUILD/venv/bin/pyinstaller" --noconfirm --clean --windowed \
    --name "$APP" \
    --icon "$BUILD/app.icns" \
    --osx-bundle-identifier io.github.pim-activator \
    --paths "$CODE" \
    --add-data "$DATA:pim_activator/data" \
    --distpath "$BUILD/out" --workpath "$BUILD/work" --specpath "$BUILD" \
    "$HERE/entry.py"

PLIST="$BUILD/out/$APP.app/Contents/Info.plist"
/usr/libexec/PlistBuddy -c "Add :CFBundleShortVersionString string $VERSION" "$PLIST" 2>/dev/null \
    || /usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$PLIST"
/usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $VERSION" "$PLIST" 2>/dev/null \
    || /usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$PLIST"
/usr/libexec/PlistBuddy -c "Add :NSHighResolutionCapable bool true" "$PLIST" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Add :LSMinimumSystemVersion string 12.0" "$PLIST" 2>/dev/null || true

# the plist was changed: sign again (ad-hoc; use a Developer ID identity instead for a rollout, see docs/INSTALL.md)
codesign --force --deep --sign "${PIM_SIGN_IDENTITY:--}" "$BUILD/out/$APP.app"

# test: the finished app starts and prints its version
"$BUILD/out/$APP.app/Contents/MacOS/$APP" --version

# .dmg with the app and a link to /Applications
STAGE="$BUILD/dmg"
mkdir -p "$STAGE"
cp -R "$BUILD/out/$APP.app" "$STAGE/"
ln -s /Applications "$STAGE/Applications"
DMG="$DIST/PIM-Activator-$VERSION-macos-$ARCH.dmg"
hdiutil create -quiet -volname "$APP $VERSION" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
cp "$MAC/docs/INSTALL.md" "$DIST/INSTALL.md"
( cd "$DIST" && shasum -a 256 "$(basename "$DMG")" > "$(basename "$DMG").sha256" )

echo "== Done:"
ls -l "$DIST"
cat "$DMG.sha256"
