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
"""Entry point. The splash is shown first; the heavy parts (Graph client, main window) are imported after it."""
import os
import sys


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--version" in argv:
        from . import APP_NAME, VERSION
        print("%s %s" % (APP_NAME, VERSION))
        return 0
    # --demo: fake data, no sign-in. --demo-soon: the same, but one role is about to expire (to see the reminder).
    soon = "--demo-soon" in argv
    demo = soon or "--demo" in argv

    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from . import APP_NAME, settings, theme
    from .splash import Splash

    app = QApplication([sys.argv[0]] + argv)
    app.setApplicationName("pim-activator")
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName("pim-activator")           # matches pim-activator.desktop: icon and grouping in the panel
    app.setQuitOnLastWindowClosed(False)              # the app lives on in the tray when the window is hidden
    app.setStyle("Fusion")                            # the same look on every desktop, so the style sheet renders alike
    font = QFont(app.font())
    font.setPixelSize(13)
    app.setFont(font)
    app.setStyleSheet(theme.set_theme(settings.Settings.load().theme))

    splash = Splash(demo)
    splash.show_now()
    splash.set_status("Loading the interface...")

    from .window import MainWindow                     # imported after the splash is on screen
    window = MainWindow(demo=demo, soon=soon)
    splash.set_status("Opening...")

    hold = 0
    try:
        hold = int(os.environ.get("PIM_SPLASH_HOLD_MS", "0"))      # test hook: keep the splash up longer
    except ValueError:
        pass

    if sys.platform == "darwin":
        from PySide6.QtCore import Qt

        def dock_clicked(state):                       # a click on the Dock icon while the window is in the menu bar
            if state == Qt.ApplicationState.ApplicationActive and window.isHidden() and window.tray is not None:
                window.restore()
        app.applicationStateChanged.connect(dock_clicked)

    def open_window():
        window.show()
        window.bring_to_front()
        splash.close_fade()
    QTimer.singleShot(max(hold, 0), open_window)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
