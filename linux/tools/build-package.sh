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
# Builds the Linux deployment package into linux/dist (run as root inside the Arch WSL, after wsl-test-setup.sh):
#   wsl -d archlinux -u root -- sh <repo>/linux/tools/build-package.sh
# Output:  pim-activator-<version>-linux.tar.gz        the archive (app, install scripts, PKGBUILD, manual, tests)
#          pim-activator-<version>-1-any.pkg.tar.zst   the ready-made Arch package
#          *.sha256, INSTALL.md                              checksums and the installation guide
set -e
SRC="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(tr -d ' \r\n' < "$SRC/VERSION")"
NAME="pim-activator-$VERSION"
DIST="$SRC/dist"

# the guide has to be for this version (it names the files)
grep -q "Guide for version $VERSION " "$SRC/docs/INSTALL.md" || { echo "docs/INSTALL.md is not for version $VERSION" >&2; exit 1; }
grep -q "^pkgver=$VERSION\$" "$SRC/packaging/PKGBUILD" || { echo "PKGBUILD pkgver is not $VERSION" >&2; exit 1; }

mkdir -p "$DIST"
rm -f "$DIST"/pim-activator-* "$DIST/INSTALL.md"
WORK="$(mktemp -d)"
STAGE="$WORK/$NAME"
mkdir -p "$STAGE/docs"

echo "== staging the files"
cp -r "$SRC/pim_activator" "$SRC/resources" "$SRC/packaging" "$SRC/tests" "$STAGE/"
cp "$SRC/VERSION" "$SRC/CHANGELOG.md" "$SRC/run.sh" "$STAGE/"
[ -f "$SRC/../LICENSE" ] && cp "$SRC/../LICENSE" "$STAGE/LICENSE"      # the licence travels with the package
cp "$SRC/docs/MANUAL.md" "$SRC/docs/INSTALL.md" "$STAGE/docs/"
cp "$SRC/docs/INSTALL.md" "$STAGE/INSTALL.md"
mkdir -p "$STAGE/tools"
cp "$SRC/tools/qt_check.py" "$STAGE/tools/"          # the real-window check the manual mentions
find "$STAGE" -name '__pycache__' -type d -prune -exec rm -rf {} +

# top-level install / uninstall for the unpacked folder (the real scripts are in packaging/)
cat > "$STAGE/install.sh" <<'EOF'
#!/bin/sh
# Installs PIM Activator for the current user:  ./install.sh   (or: sh install.sh)
exec sh "$(dirname "$0")/packaging/install.sh" "$@"
EOF
cat > "$STAGE/uninstall.sh" <<'EOF'
#!/bin/sh
# Removes the user install:  ./uninstall.sh [--purge]
exec sh "$(dirname "$0")/packaging/uninstall.sh" "$@"
EOF

# permissions: files 644, folders 755, the scripts executable
find "$STAGE" -type d -exec chmod 755 {} +
find "$STAGE" -type f -exec chmod 644 {} +
chmod 755 "$STAGE/install.sh" "$STAGE/uninstall.sh" "$STAGE/run.sh" \
          "$STAGE/packaging/install.sh" "$STAGE/packaging/uninstall.sh" "$STAGE/packaging/pim-activator"

echo "== the archive"
tar --owner=0 --group=0 --numeric-owner -czf "$DIST/$NAME-linux.tar.gz" -C "$WORK" "$NAME"

echo "== the Arch package (makepkg does not run as root, so a build user does it)"
id builder >/dev/null 2>&1 || useradd -m builder
rm -rf /home/builder/pkgbuild /home/builder/out
mkdir -p /home/builder/pkgbuild /home/builder/out
cp -r "$STAGE" /home/builder/pkgbuild/
chown -R builder /home/builder/pkgbuild /home/builder/out
su builder -c "cd /home/builder/pkgbuild/$NAME/packaging && PKGDEST=/home/builder/out makepkg -f --noconfirm 2>&1 | tail -3"
cp /home/builder/out/"$NAME"-1-any.pkg.tar.zst "$DIST/"

cp "$SRC/docs/INSTALL.md" "$DIST/INSTALL.md"
( cd "$DIST" && for f in "$NAME-linux.tar.gz" "$NAME-1-any.pkg.tar.zst"; do sha256sum "$f" > "$f.sha256"; done )
rm -rf "$WORK"

echo "== done"
ls -l "$DIST"
echo
cat "$DIST"/*.sha256
