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
"""Runs the REAL window (PySide6) without a screen (offscreen platform), clicks its buttons, waits for the background
work and saves screenshots. Usage (on Linux, or in WSL):  python3 tools/qt_check.py [output_folder]
Prints one PASS/FAIL line per check and exits 1 if anything failed. Uses the demo client, so no sign-in is needed."""
import os
import sys
import tempfile
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PIM_CONFIG_DIR"] = tempfile.mkdtemp(prefix="pim-qt-check-")
os.environ.setdefault("PIM_FAKE_NOW", "10:00")
os.environ.setdefault("PIM_SETTLE_MS", "0")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "docs", "screenshots")
os.makedirs(OUT, exist_ok=True)

from PySide6.QtGui import QFont                                   # noqa: E402
from PySide6.QtWidgets import QApplication, QSystemTrayIcon       # noqa: E402

from pim_activator import demo as demo_mod, settings as S, theme   # noqa: E402

_real_sleep = time.sleep
demo_mod.time.sleep = lambda seconds: _real_sleep(min(seconds, 0.05))      # a fast demo

app = QApplication(["qt_check"])
app.setStyle("Fusion")
font = QFont(app.font())
font.setPixelSize(13)
app.setFont(font)
app.setStyleSheet(theme.set_theme("dark"))
app.setQuitOnLastWindowClosed(False)

failures = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  (" + str(detail) + ")") if detail != "" else ""))
    if not ok:
        failures.append(name)


def wait(condition, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if condition():
            return True
        _real_sleep(0.01)
    app.processEvents()
    return condition()


def shot(widget, name):
    app.processEvents()
    path = os.path.join(OUT, name)
    widget.grab().save(path)
    return path


# ---- the splash
from pim_activator.splash import Splash                           # noqa: E402

splash = Splash(demo=True)
splash.show_now()
splash.set_status("Loading the interface...")
shot(splash, "linux-splash.png")
check("splash shows and paints", splash.isVisible() and not splash.grab().isNull())
splash.close()

# ---- the window
from pim_activator.window import MainWindow                       # noqa: E402

w = MainWindow(demo=True)
w.show()
app.processEvents()
check("window opens signed out with the Sign in button", not w.connected and w.btn_signin.isVisible() and w.panel_signin.isVisible())
check("no list tools while signed out", not w.tools.isVisible())
shot(w, "linux-1-signed-out.png")
print("INFO  system tray available in this environment:", QSystemTrayIcon.isSystemTrayAvailable())

check("the filter box does not start with the focus (no red outline)", not w.filter.hasFocus())
hint = w.panel_signin.findChildren(type(w.loading_text))[1]
check("sign-in explanation is not clipped", hint.height() >= hint.heightForWidth(hint.width()) > 20, hint.height())
w.btn_signin.click()
check("shows the loading state while signing in", w.busy and w.panel_loading.isVisible())
check("loading text is not clipped", w.loading_text.height() >= w.loading_text.heightForWidth(w.loading_text.width()))
shot(w, "linux-0-loading.png")
check("signs in (real thread, signal back to the window)", wait(lambda: w.connected and len(w.roles) == 13))
check("a chip per role", len(w.chips) == 13, len(w.chips))
check("status card shows the account", "adm.firstname.lastname@contoso.com" in w.account.full_text())
check("both headers visible", w.dir_header.isVisible() and w.group_header.isVisible())
check("no scrollbar needed at the default size", not w.scroll.verticalScrollBar().isVisible())
chip_geometries = [c.geometry() for c in w.chips.values() if c.isVisible()]
viewport = w.scroll.viewport().width()
check("chips stay inside the list area", all(g.right() <= viewport + 1 and g.width() > 20 for g in chip_geometries))
shot(w, "linux-2-signed-in.png")
w.btn_light.click()                                   # the same window in the light theme (the README switches by GitHub theme)
app.processEvents()
shot(w, "linux-2-signed-in-light.png")
w.btn_dark.click()
app.processEvents()

# ---- ticking and activating
w.chips["Application Administrator"].click()
w.chips["Teams Administrator"].click()
check("clicking chips selects roles", w.selected == {"Application Administrator", "Teams Administrator"}, sorted(w.selected))
check("Activate selected shows the count", w.btn_selected.text() == "Activate selected (2)" and w.btn_selected.isEnabled())
shot(w, "linux-3-selected.png")
w.btn_selected.click()
check("activates the selected roles", wait(lambda: "2 activated for 4 hours" in w.message.full_text()), w.message.full_text())
check("chips of activated roles are active and cannot be ticked",
      wait(lambda: not w.chips["Teams Administrator"].isEnabled()) and w.chips["Teams Administrator"]._active)

w.btn_excluded.click()
check("SecurityAdministrator button gives 2 hours", wait(lambda: w.message.full_text() == "1 activated for 2 hours."), w.message.full_text())
check("that button is now disabled and says so", wait(lambda: "is active" in w.btn_excluded.text() and not w.btn_excluded.isEnabled()), w.btn_excluded.text())

# ---- the filter
w.filter.setText("admin")
app.processEvents()
visible = [n for n, c in w.chips.items() if c.isVisible()]
check("filter hides roles that do not match", 0 < len(visible) < 13 and all("admin" in n.lower() for n in visible), len(visible))
w.filter.setText("zzz")
app.processEvents()
check("filter with no match says so", "No roles match the filter" in w.empty.text() and w.empty.isVisible())
w.filter.setText("")
app.processEvents()

# ---- the switch turns itself on when the working day starts; mute switch
w.on_tick()
check("switch turns itself on in working hours", w.auto_renew and w.switch.isChecked() and w.settings.auto_renew_day == S.today())
w.switch.click()
w.on_tick()
check("switch stays off today once it was switched off by hand", not w.auto_renew and not w.switch.isChecked()
      and w.settings.auto_renew_off_day == S.today())
w.mute_switch.click()
check("mute switch mutes", w.settings.mute_notifications and w.mute_switch.isChecked() and "muted" in w.message.full_text())
w.mute_switch.click()
check("mute switch unmutes", not w.settings.mute_notifications and not w.mute_switch.isChecked())

# ---- working hours can be changed in the window
w.work_end_edit.setText("17:15")
w.apply_work_hours()
check("working hours can be changed in the window", w.settings.work_end == "17:15" and "17:15" in w.auto_label.text()
      and "17:15" in w.auto_hint.text())
w.work_end_edit.setText("07:00")
w.apply_work_hours()
check("an end before the start is refused", w.settings.work_end == "17:15" and w.work_end_edit.text() == "17:15")
w.work_start_edit.setText("nonsense")
w.apply_work_hours()
check("a wrong time is refused", w.settings.work_start == "07:30" and w.work_start_edit.text() == "07:30")
w.work_end_edit.setText("16:30")
w.apply_work_hours()
check("working hours back to the default", w.settings.work_end == "16:30" and "16:30" in w.auto_label.text())

# ---- automatic renewal switch and the renewal itself
w.switch.click()
check("switch turns on during working hours", w.auto_renew and w.settings.auto_renew_day == S.today())
from datetime import datetime, timedelta                          # noqa: E402

w.client._state["Global Reader"] = datetime.now() + timedelta(minutes=2)
w.load_roles()
wait(lambda: not w.busy)
os.environ["PIM_FAKE_NOW"] = "14:40"
w.on_tick()
check("auto-renew does nothing 5 minutes before the end", "renewed" not in w.message.full_text(), w.message.full_text())
w.client._state["Global Reader"] = datetime.now() - timedelta(seconds=5)
w.load_roles()
wait(lambda: not w.busy)
w.on_tick()
check("auto-renew activates the role again after it expired, for 2 hours at 14:40",
      wait(lambda: "1 role re-activated automatically for 2 hours" in w.message.full_text()), w.message.full_text())
os.environ["PIM_FAKE_NOW"] = "16:30"
w.on_tick()
check("switch turns itself off at 16:30", not w.auto_renew and not w.switch.isChecked() and "Working hours are over" in w.message.full_text())
w.switch.click()
check("switch cannot be turned on at 16:30", not w.auto_renew and "only works during working hours" in w.message.full_text())
os.environ["PIM_FAKE_NOW"] = "10:00"

# ---- theme, narrow window, messages
w.toggle_log()
check("messages log opens", w.log_view.isVisible() and "Connected." in w.log_view.toPlainText())
w.toggle_log()
w.btn_light.click()
app.processEvents()
check("light theme applies", theme.name == "light" and w.settings.theme == "light")
shot(w, "linux-4-light.png")
w.btn_dark.click()
w.resize(w.minimumWidth(), 820)
app.processEvents()
check("window can be as narrow as 640", w.width() <= 700, w.width())
header_right = w.status_title.mapTo(w, w.status_title.rect().topRight()).x()
check("status card stays inside the narrow window", header_right <= w.width(), header_right)
shot(w, "linux-5-narrow.png")
w.resize(800, 880)

# ---- the close question (with a tray present it appears when the window is closed)
from PySide6.QtCore import QTimer                                 # noqa: E402
from PySide6.QtWidgets import QPushButton                         # noqa: E402


def pick(button_text):
    def go():
        dialog = app.activeModalWidget()
        if dialog is None:
            return
        shot(dialog, "linux-6-close-question.png")
        for b in dialog.findChildren(QPushButton):
            if b.text() == button_text:
                b.click()
                return
        dialog.reject()
    return go


QTimer.singleShot(300, pick("Cancel"))
check("close question: Cancel answers 'nothing'", w.ask_close() is None)
QTimer.singleShot(300, pick("Keep in system tray"))
check("close question: 'Keep in system tray' answers tray", w.ask_close() == "tray")
QTimer.singleShot(300, pick("Close app"))
check("close question: 'Close app' answers exit", w.ask_close() == "exit")

# ---- the "Activate all" confirmation (same style as the close question)
def pick_all(button_text):
    def go():
        dialog = app.activeModalWidget()
        if dialog is None:
            return
        shot(dialog, "linux-7-activate-all.png")
        for b in dialog.findChildren(QPushButton):
            if b.text() == button_text:
                b.click()
                return
        dialog.reject()
    return go


some = [r for r in w.roles if not r.active][:5]
QTimer.singleShot(300, pick_all("Cancel"))
check("activate all question: Cancel answers no", w.ask_activate_all(some, 4) is False)
QTimer.singleShot(300, pick_all("Activate all"))
check("activate all question: 'Activate all' answers yes", w.ask_activate_all(some, 4) is True)

# ---- the manual and the changelog
w.show_doc("Manual", "MANUAL.md")
w.show_doc("Changelog", "CHANGELOG.md")
check("manual and changelog windows open with text", len(w._docs) == 2 and all(d.isVisible() for d in w._docs))
for d in w._docs:
    d.close()

# ---- closing: no tray on the offscreen platform, so closing just quits and saves the settings
w.justification.setText("Patching")
w.close()
check("closing saves the settings", S.Settings.load().justification == "Patching")

print("\n%d check(s) failed" % len(failures) if failures else "\nAll checks passed")
sys.exit(1 if failures else 0)
