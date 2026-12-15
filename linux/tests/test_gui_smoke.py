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
"""Smoke test of the interface code WITHOUT Qt: PySide6 is replaced by a stand-in that accepts any call.

This runs every line of the window logic (sign-in, loading, activation, renewal, end of day, reminder, tray fallbacks) and
catches typos, wrong names and broken logic. It cannot show that the Qt calls themselves are right: only a real run on
Linux does that (see docs/MANUAL.md, 'Checking a new build').
"""
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ---- the stand-in for PySide6 ---------------------------------------------------------------------------------------
_CLASSES = {}


class _Meta(type):
    def __getattr__(cls, name):                        # Qt.AlignmentFlag.AlignCenter and the like
        if name.startswith("_"):
            raise AttributeError(name)
        return _make(name)

    def __or__(cls, other):                            # Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        return cls

    __ror__ = __or__


class Dummy(metaclass=_Meta):
    def __init__(self, *args, **kwargs):
        pass

    def __call__(self, *args, **kwargs):
        return Dummy()

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return Dummy()

    def __bool__(self):
        return False                                    # so "x or default" falls back to the default

    def __iter__(self):
        return iter(())

    def __int__(self):
        return 0

    __index__ = __int__

    def __or__(self, other):
        return self

    __ror__ = __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __rtruediv__ = __or__
    __floordiv__ = __rfloordiv__ = __mod__ = __rmod__ = __or__
    __lt__ = __le__ = __gt__ = __ge__ = lambda self, other: False

    def __neg__(self):
        return self

    def __float__(self):
        return 0.0


def _make(name):
    if name not in _CLASSES:
        _CLASSES[name] = type(name, (Dummy,), {})
    return _CLASSES[name]


def _fake_module(name):
    module = types.ModuleType(name)
    module.__getattr__ = lambda attr: _make(attr)
    return module


_pkg = types.ModuleType("PySide6")
_pkg.__path__ = []
sys.modules["PySide6"] = _pkg
for _sub in ("QtCore", "QtGui", "QtWidgets"):
    _m = _fake_module("PySide6." + _sub)
    sys.modules["PySide6." + _sub] = _m
    setattr(_pkg, _sub, _m)

from pim_activator import demo as demo_mod, graph, settings as S, window as window_mod   # noqa: E402


def _sync_run(self, work, callback):                  # run the "thread" work at once
    try:
        result, error = work(), None
    except Exception as ex:
        result, error = None, ex
    callback(result, error)


window_mod.Bridge.run = _sync_run
demo_mod.time.sleep = lambda seconds: None


class Edit:
    """A text box with a fixed value."""

    def __init__(self, value):
        self.value = value

    def text(self):
        return self.value

    def setFocus(self):
        pass


class WindowSmokeTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.environ["PIM_CONFIG_DIR"] = self.dir.name
        os.environ["PIM_FAKE_NOW"] = "10:00"
        os.environ["PIM_SETTLE_MS"] = "0"
        for key in ("PIM_DEMO_SECONDS", "PIM_DEMO_EXTEND_FAIL", "PIM_DEMO_EXTEND_SILENT"):
            os.environ.pop(key, None)

    def tearDown(self):
        for key in ("PIM_CONFIG_DIR", "PIM_FAKE_NOW", "PIM_SETTLE_MS", "PIM_DEMO_SECONDS", "PIM_DEMO_EXTEND_FAIL",
                    "PIM_DEMO_EXTEND_SILENT"):
            os.environ.pop(key, None)
        self.dir.cleanup()

    def window(self, soon=False):
        w = window_mod.MainWindow(demo=True, soon=soon)
        w.tray = None                                  # no tray in the stand-in: notifications go to notify-send (absent here)
        # the stand-in's text boxes return nothing: give the window real values to read
        w.justification, w.ticket, w.ticket_system = Edit("Admin work"), Edit("12345"), Edit("Ticketsystem")
        w.ask_activate_all = lambda chosen, hours: True            # the styled confirmation (real Qt: tools/qt_check.py)
        return w

    def msg(self, w):
        return w.message.full_text()

    def test_starts_signed_out(self):
        w = self.window()
        self.assertFalse(w.connected)
        self.assertEqual(w.roles, [])
        self.assertEqual(self.msg(w), "Press Sign in to connect.")
        self.assertEqual(w.account.full_text(), "Press Sign in to connect")

    def test_sign_in_loads_the_roles(self):
        w = self.window()
        w.sign_in()
        self.assertTrue(w.connected)
        self.assertEqual(w.account.full_text(), "adm.firstname.lastname@contoso.com")
        self.assertEqual(len(w.roles), 13)
        self.assertEqual(len(w.chips), 13)
        self.assertEqual(w.status_title.full_text(), "Connected")
        self.assertIn("13 eligible roles, 1 active", w.count.full_text())
        excluded = [r.name for r in w.roles if r.excluded]
        self.assertEqual(excluded, ["SecurityAdministrator (Member)"])

    def test_activate_selected_uses_the_duration_box(self):
        w = self.window()
        w.sign_in()
        w.on_chip_toggled("Application Administrator", True)
        w.on_chip_toggled("Teams Administrator", True)
        chosen = [r for r in w.roles if r.name in w.selected]
        w.activate(chosen)
        self.assertIn("2 activated for 4 hours", self.msg(w))
        self.assertEqual(w.selected, set())
        by = {r.name: r for r in w.roles}
        self.assertTrue(by["Application Administrator"].active)
        self.assertAlmostEqual((by["Teams Administrator"].until - datetime.now()).total_seconds(), 4 * 3600, delta=60)

    def test_security_administrator_gets_two_hours_alone_and_mixed(self):
        w = self.window()
        w.sign_in()
        sec = [r for r in w.roles if r.excluded]
        w.activate(sec)
        self.assertEqual(self.msg(w), "1 activated for 2 hours.")
        w2 = self.window()
        w2.sign_in()
        mixed = [r for r in w2.roles if r.excluded or r.name == "Exchange Administrator"]
        w2.activate(mixed)
        self.assertIn("1 activated for 4 hours", self.msg(w2))
        self.assertIn("1 activated for 2 hours", self.msg(w2))

    def test_failures_are_reported_with_the_reason(self):
        w = self.window()
        w.sign_in()
        broken = [r for r in w.roles if r.name == "Entra-Break-Glass (Owner)"] + \
                 [r for r in w.roles if r.name == "Teams Administrator"]
        w.activate(broken)
        text = self.msg(w)
        self.assertIn("1 activated for 4 hours, 1 failed.", text)
        self.assertEqual(w.banner_kind, "warn")
        self.assertIn("Entra-Break-Glass (Owner): Requires approval from a PIM admin", w.log_lines[0])

    def test_activate_needs_a_justification(self):
        w = self.window()
        w.sign_in()
        w.justification = Edit("  ")
        w.activate([w.roles[0]])
        self.assertEqual(self.msg(w), "Enter a justification first.")

    def test_auto_renew_waits_for_expiry_and_then_activates_again(self):
        os.environ["PIM_FAKE_NOW"] = "14:40"
        os.environ["PIM_DEMO_SECONDS"] = "120"                      # Global Reader runs out in 2 minutes
        w = self.window()
        w.settings.auto_renew = True
        w.settings.auto_renew_day = S.today()
        w.auto_renew = True
        w.sign_in()
        w.on_tick()
        self.assertNotIn("renewed", self.msg(w))                    # nothing is done 5 minutes before the end
        gr = [r for r in w.roles if r.name == "Global Reader"][0]
        self.assertAlmostEqual((gr.until - datetime.now()).total_seconds(), 120, delta=30)
        self.assertIn("Global Reader", w.scheduler.pending)
        w.client._state["Global Reader"] = datetime.now() - timedelta(seconds=5)       # it has run out now
        w.load_roles()
        w.on_tick()
        self.assertIn("1 role re-activated automatically for 2 hours", self.msg(w))
        self.assertTrue([r for r in w.roles if r.name == "Global Reader"][0].active)
        self.assertTrue([r for r in w.roles if r.name == "Global Reader"][0].active)

    def test_switch_turns_itself_off_at_the_end_of_the_day(self):
        os.environ["PIM_FAKE_NOW"] = "16:30"
        os.environ["PIM_DEMO_SECONDS"] = "120"
        w = self.window()
        w.settings.auto_renew_day = S.today()
        w.auto_renew = True
        w.settings.auto_renew = True
        w.sign_in()
        w.on_tick()
        self.assertFalse(w.auto_renew)
        self.assertFalse(w.settings.auto_renew)
        self.assertIn("Working hours are over (16:30)", self.msg(w))
        self.assertIn("You can still activate roles by hand.", self.msg(w))
        self.assertIn("expire in 2 minutes", self.msg(w))                              # one combined notice
        gr = [r for r in w.roles if r.name == "Global Reader"][0]
        self.assertLess((gr.until - datetime.now()).total_seconds(), 300)               # and nothing was renewed

    def test_switch_cannot_be_turned_on_outside_working_hours(self):
        for hhmm in ("07:29", "16:30", "18:00"):
            os.environ["PIM_FAKE_NOW"] = hhmm
            w = self.window()
            w.on_switch(True)
            self.assertFalse(w.auto_renew, hhmm)
            self.assertIn("only works during working hours (07:30 - 16:30)", self.msg(w))
            self.assertIn("You can still activate roles by hand.", self.msg(w))
        os.environ["PIM_FAKE_NOW"] = "07:30"
        w = self.window()
        w.on_switch(True)
        self.assertTrue(w.auto_renew)
        self.assertTrue(w.settings.auto_renew)
        self.assertEqual(w.settings.auto_renew_day, S.today())
        w.on_switch(False)
        self.assertFalse(w.auto_renew)
        self.assertEqual(self.msg(w), "Automatic renewal is off.")

    def test_manual_activation_works_at_any_time_of_day(self):
        os.environ["PIM_FAKE_NOW"] = "18:00"
        w = self.window()
        w.sign_in()
        w.activate([r for r in w.roles if r.name == "Exchange Administrator"])
        self.assertIn("1 activated for 4 hours", self.msg(w))

    def test_reminder_when_the_switch_is_off(self):
        os.environ["PIM_DEMO_SECONDS"] = "170"
        w = self.window()
        w.settings.auto_renew_off_day = S.today()                                       # switched off by hand today
        w.sign_in()
        w.on_tick()
        self.assertIn("Your PIM roles expire in 3 minutes.", self.msg(w))
        before = len(w.log_lines)
        w.on_tick()
        self.assertEqual(len(w.log_lines), before)                                      # only once

    def test_switch_turns_itself_on_when_the_working_day_starts(self):
        os.environ["PIM_FAKE_NOW"] = "07:29"
        w = self.window()
        w.on_tick()
        self.assertFalse(w.auto_renew)                                                  # before 07:30: nothing
        os.environ["PIM_FAKE_NOW"] = "07:30"
        w.on_tick()
        self.assertTrue(w.auto_renew)
        self.assertEqual(w.settings.auto_renew_day, S.today())
        self.assertIn("Automatic re-activation is on until 16:30", self.msg(w))
        w.on_switch(False)                                                              # switched off by hand ...
        w.on_tick()
        self.assertFalse(w.auto_renew)                                                  # ... stays off today
        self.assertEqual(w.settings.auto_renew_off_day, S.today())
        w.on_switch(True)
        self.assertEqual(w.settings.auto_renew_off_day, "")

    def test_mute_hides_the_pop_ups_but_not_the_messages(self):
        w = self.window()
        shown = []
        w.balloon = lambda text, warning: shown.append(text)
        w.notify("First", "ok")
        self.assertEqual(shown, ["First"])
        w.mute_switch.setChecked(True)
        w.on_mute(True)
        self.assertTrue(w.settings.mute_notifications)
        w.notify("Second", "warn")
        self.assertEqual(shown, ["First"])                                              # no pop-up
        self.assertEqual(self.msg(w), "Second")                                         # still in the window
        w.tray = self.FakeTray()
        w.hide_to_tray()
        self.assertFalse(any(c[0] == "message" for c in w.tray.calls))
        w.on_mute(False)
        w.notify("Third", "ok")
        self.assertEqual(shown, ["First", "Third"])

    def test_activate_all_skips_the_excluded_role(self):
        w = self.window()
        w.sign_in()
        everything = [r for r in w.roles if not r.active and not r.excluded]
        w.activate(everything, all_=True)
        by = {r.name: r for r in w.roles}
        self.assertFalse(by["SecurityAdministrator (Member)"].active)
        self.assertIn("activated for 4 hours", self.msg(w))

    def test_theme_switch_and_log_toggle_run(self):
        w = self.window()
        w.apply_theme("light")
        self.assertEqual(w.settings.theme, "light")
        w.apply_theme("dark")
        w.toggle_log()
        w.apply_filter()
        w.select_all()
        w.clear_selection()

    # ---- tray, closing, documents
    class FakeTray:
        def __init__(self):
            self.calls = []
            self.visible = False

        def setVisible(self, v):
            self.visible = v
            self.calls.append(("visible", v))

        def isVisible(self):
            return self.visible

        def showMessage(self, *args):
            self.calls.append(("message", args[1]))

        def setToolTip(self, text):
            self.calls.append(("tip", text))

    class FakeEvent:
        def __init__(self):
            self.accepted = None

        def accept(self):
            self.accepted = True

        def ignore(self):
            self.accepted = False

    def test_close_asks_when_there_is_a_tray(self):
        for choice, accepted, hidden in (("tray", False, True), (None, False, False), ("exit", True, False)):
            w = self.window()
            w.tray = self.FakeTray()
            w.ask_close = lambda c=choice: c
            ev = self.FakeEvent()
            w.closeEvent(ev)
            self.assertEqual(ev.accepted, accepted, choice)
            self.assertEqual(any(c[0] == "message" and "Still running" in c[1] for c in w.tray.calls), hidden, choice)
            self.assertEqual(w.exiting, choice == "exit")

    def test_close_without_a_tray_just_quits_and_saves(self):
        w = self.window()
        w.justification = Edit("Patching")
        ev = self.FakeEvent()
        w.closeEvent(ev)
        self.assertTrue(ev.accepted)
        self.assertEqual(S.Settings.load().justification, "Patching")

    def test_restore_and_balloon_with_a_tray(self):
        w = self.window()
        w.tray = self.FakeTray()
        w.restore()
        self.assertNotIn(("visible", False), w.tray.calls)          # the icon stays in the tray (1.0.3)
        w.notify("Your PIM roles expire in 5 minutes.", "warn")
        self.assertEqual(w.message_kind, "warn")
        self.assertTrue(any(c[0] == "message" and "Click to open the app" in c[1] for c in w.tray.calls))

    def test_manual_and_changelog_open(self):
        w = self.window()
        w.show_doc("Manual", "MANUAL.md")
        w.show_doc("Changelog", "CHANGELOG.md")
        self.assertEqual(len(w._docs), 2)

    # ---- painting code (runs against the stand-in, so only name and logic errors show)
    def test_custom_widgets_paint_without_errors(self):
        from pim_activator import widgets
        for key in ("dark", "light"):
            window_mod.theme.set_theme(key)
            widgets.Background().paintEvent(None)
            widgets.Card(accent=True).paintEvent(None)
            widgets.Card(shadow=False).paintEvent(None)
            widgets.Dot().paintEvent(None)
            sw = widgets.Switch()
            sw.paintEvent(None)
            sw.enterEvent(None)
            sw.leaveEvent(None)
            label_ = widgets.ElidedLabel("a long account name@contoso.com")
            label_.paintEvent(None)
            self.assertEqual(label_.full_text(), "a long account name@contoso.com")
            chip = widgets.Chip("Global Reader", "2h 21m", True, "tip")
            chip.paintEvent(None)
            chip.sizeHint()
            chip.update_state("", False, "tip")
            chip.enterEvent(None)
            chip.leaveEvent(None)
            chip.paintEvent(None)

    def test_flow_layout_wraps(self):
        from pim_activator import widgets

        class Size:
            def __init__(self, w, h):
                self._w, self._h = w, h

            def width(self):
                return self._w

            def height(self):
                return self._h

        class Item:
            def __init__(self, w, h=30, empty=False):
                self.size, self.rect, self.empty = Size(w, h), None, empty

            def sizeHint(self):
                return self.size

            def isEmpty(self):
                return self.empty

            def setGeometry(self, r):
                self.rect = r

        class Rect:                                       # what the layout asks of the rectangle
            def __init__(self, x, y, w):
                self._x, self._y, self._w = x, y, w

            def adjusted(self, a, b, c, d):
                return self

            def x(self):
                return self._x

            def y(self):
                return self._y

            def right(self):
                return self._x + self._w

        flow = widgets.FlowLayout()
        flow.contentsMargins = lambda: type("M", (), {"left": lambda s: 0, "right": lambda s: 0, "top": lambda s: 0,
                                                       "bottom": lambda s: 0})()
        items = [Item(100), Item(100), Item(100), Item(100, empty=True), Item(100)]
        for item in items:
            flow.addItem(item)
        self.assertEqual(flow.count(), 5)
        height = flow._layout(Rect(0, 0, 250), True)               # 250 wide, 4 visible items (one is hidden): 2 per line
        self.assertEqual(height, 2 * 30 + flow._v)
        self.assertIsNone(flow.itemAt(9))

    def test_splash_paints(self):
        from pim_activator import splash as splash_mod
        for key in ("dark", "light"):
            window_mod.theme.set_theme(key)
            s = splash_mod.Splash(demo=True)
            s.set_status("Loading the interface...")
            s.paintEvent(None)
            s.close_fade()

    def test_entry_point_prints_the_version(self):
        from pim_activator import main as main_mod, VERSION
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(main_mod.main(["--version"]), 0)
        self.assertIn(VERSION, buf.getvalue())


if __name__ == "__main__":
    unittest.main()
