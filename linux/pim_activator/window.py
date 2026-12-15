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
"""The main window. Thin on purpose: the logic lives in settings.py, graph.py and renew.py (all tested without a screen)."""
import os
import subprocess
import sys
import threading
from datetime import datetime, timedelta

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMenu, QPlainTextEdit, QProgressBar, QPushButton,
                               QScrollArea, QSystemTrayIcon, QTextBrowser, QVBoxLayout, QWidget)

from . import APP_NAME, VERSION, renew, resources, settings as S, theme
from .demo import DemoClient
from . import graph
from .graph import GraphClient
from .notify import notify_command
from .widgets import Background, Card, Chip, Dot, ElidedLabel, FlowLayout, Switch

CENTER = Qt.AlignmentFlag.AlignCenter
TRAY_NAME = "menu bar" if sys.platform == "darwin" else "system tray"


# ------------------------------------------------------------------------------------------------ helpers
def button(text, role="ghost", tooltip=None):
    b = QPushButton(text)
    b.setProperty("role", role)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    if tooltip:
        b.setToolTip(tooltip)
    return b


def label(text="", muted=False, px=None, bold=False, wrap=False, align=None):
    lbl = QLabel(text)
    if muted:
        lbl.setProperty("muted", True)
    font = lbl.font()
    if px:
        font.setPixelSize(px)
    if bold:
        font.setBold(True)
    lbl.setFont(font)
    lbl.setWordWrap(wrap)
    if align is not None:
        lbl.setAlignment(align)
    return lbl


def fit_wrapped(lbl, width, text=None):
    """A word-wrapped label inside a centred layout reports too little height and gets clipped. Give it a fixed width and
    the height that width needs (call again after changing the text)."""
    if text is not None:
        lbl.setText(text)
    lbl.setFixedWidth(width)
    lbl.setMinimumHeight(max(0, lbl.heightForWidth(width)))        # -1 while the text is still empty
    return lbl


def time_text(role):
    if not role.active or role.until is None:
        return ""
    minutes = (role.until - datetime.now()).total_seconds() / 60.0
    if minutes < 1:
        return "expiring"
    h, m = int(minutes // 60), int(minutes % 60)
    return "%dh %dm" % (h, m) if h >= 1 else "%dm" % m


def role_tip(role):
    if not role.active:
        state = "Eligible"
    else:
        t = time_text(role)
        state = "Active" + (" - " + t if t and t != "expiring" else " (expiring)" if t else "")
    return "%s (%s) - %s" % (role.name, "Group" if role.is_group else "Directory", state)


def plural(n, word):
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


class Bridge(QObject):
    """Runs a blocking call (Graph, sign-in) on a thread and hands the result back on the interface thread."""
    finished = Signal(int, object, object)

    def __init__(self):
        super().__init__()
        self._callbacks = {}
        self._n = 0
        self.finished.connect(self._on_finished)

    def run(self, work, callback):
        self._n += 1
        n = self._n
        self._callbacks[n] = callback
        threading.Thread(target=self._work, args=(n, work), daemon=True).start()

    def _work(self, n, work):
        try:
            result, error = work(), None
        except Exception as ex:                      # shown to the user, never lost on the thread
            result, error = None, ex
        self.finished.emit(n, result, error)

    def _on_finished(self, n, result, error):
        callback = self._callbacks.pop(n, None)
        if callback:
            callback(result, error)


def activate_groups(client, groups, params, extend):
    """Worker-thread part of an activation: one call per duration. groups = [(hours, [roles])]."""
    out = []
    for hours, roles in groups:
        out.append((hours, client.activate(roles, hours, params["justification"], params["ticket_number"],
                                           params["ticket_system"], extend=extend)))
    return out


# ------------------------------------------------------------------------------------------------ window
class MainWindow(QMainWindow):
    log_signal = Signal(str)

    def __init__(self, demo=False, soon=False):
        super().__init__()
        self.demo = demo
        self.settings = S.Settings.load()
        self.client = DemoClient(soon) if demo else GraphClient()
        self.scheduler = renew.Scheduler(self.settings)
        self.bridge = Bridge()
        self.roles, self.chips, self.selected = [], {}, set()
        self.tray = None                                   # set up in _init_tray; events can arrive before that
        self.connected = self.busy = self.exiting = False
        self.auto_renew = self.settings.auto_renew
        self.log_lines = []
        self.message_kind = "info"
        self.banner_kind = "warn"
        self._docs = []

        self.setWindowTitle("%s %s%s" % (APP_NAME, VERSION, " (demo)" if demo else ""))
        self.resize(800, 940)
        self.setMinimumSize(640, 660)
        icon_path = resources.find("app-icon.png")
        self.app_icon = QIcon(icon_path) if icon_path else QIcon()
        self.setWindowIcon(self.app_icon)

        self._build()
        self._init_tray()
        self.log_signal.connect(lambda text: self.set_message(text, "info"))
        self.apply_theme(self.settings.theme, save=False)
        self.set_pill("amber", "Not signed in")
        self.account.set_full_text("Press Sign in to connect")
        self.set_message("Press Sign in to connect.", "info")
        self.update_state()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.on_tick)
        self.timer.start(15000)

    # ---------------------------------------------------------------------------- building
    def _wants_window_buttons(self):
        mode = self.settings.window_buttons
        if mode != "auto":
            return mode == "on"
        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
        return QApplication.platformName() == "wayland" and "KDE" not in desktop     # KWin draws its own title bar

    def _toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def _build(self):
        s = self.settings
        root = Background()
        root.setObjectName("root")
        root.setFocusPolicy(Qt.FocusPolicy.ClickFocus)     # focus starts here, not in the filter box (no red outline at start)
        self.setCentralWidget(root)
        root.setFocus()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(22, 16, 22, 14)
        outer.setSpacing(14)

        # header: logo, dark/light switch, status card
        head = QHBoxLayout()
        head.setSpacing(0)
        self.logo = QLabel()
        head.addWidget(self.logo)
        head.addSpacing(20)
        seg = Card(radius=9, shadow=False)
        seg_l = QHBoxLayout(seg)
        seg_l.setContentsMargins(3, 3, 3, 3)
        seg_l.setSpacing(0)
        self.btn_dark, self.btn_light = button("Dark", "seg"), button("Light", "seg")
        group = QButtonGroup(self)
        group.setExclusive(True)
        for b in (self.btn_dark, self.btn_light):
            b.setCheckable(True)
            group.addButton(b)
            seg_l.addWidget(b)
        self.btn_dark.clicked.connect(lambda: self.apply_theme("dark"))
        self.btn_light.clicked.connect(lambda: self.apply_theme("light"))
        head.addWidget(seg, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addSpacing(16)
        head.addStretch(1)

        status = Card(radius=14)
        status.setMinimumWidth(200)
        st = QHBoxLayout(status)
        st.setContentsMargins(16, 12, 16, 12)
        st.setSpacing(14)
        self.dot = Dot()
        st.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(3)
        self.status_title = ElidedLabel("Starting")
        bold = self.status_title.font()
        bold.setBold(True)
        bold.setPixelSize(14)
        self.status_title.setFont(bold)
        self.account = ElidedLabel("")
        self.count = ElidedLabel("")
        for w in (self.account, self.count):
            w.setProperty("muted", True)
            f = w.font()
            f.setPixelSize(12)
            w.setFont(f)
        for w in (self.status_title, self.account, self.count):
            col.addWidget(w)
        st.addLayout(col, 1)
        head.addWidget(status, 0)          # natural width, right-aligned; shrinks (with an ellipsis) when the window is narrow
        # own window buttons for compositors that draw no title bar (Hyprland / Caelestia, other Wayland tiling shells)
        self.window_btns = []
        if self._wants_window_buttons():
            head.addSpacing(10)
            for text, tip, slot in (("–", "Minimize", self.showMinimized), ("□", "Maximize / restore", self._toggle_max),
                                    ("✕", "Close", self.close)):
                b = button(text, "ghost", tip)
                b.setFixedWidth(34)
                b.clicked.connect(slot)
                head.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
                self.window_btns.append(b)
        outer.addLayout(head)

        # banner for errors and partly failed activations
        self.banner = QFrame()
        self.banner.setObjectName("banner")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(16, 11, 16, 11)
        self.banner_text = label(wrap=True)
        bl.addWidget(self.banner_text)
        self.banner.hide()
        outer.addWidget(self.banner)

        # roles card
        roles_card = Card()
        rl = QVBoxLayout(roles_card)
        rl.setContentsMargins(20, 18, 20, 8)
        rl.setSpacing(0)
        bar = QHBoxLayout()
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter roles...")
        self.filter.setFixedWidth(260)
        self.filter.textChanged.connect(self.apply_filter)
        bar.addWidget(self.filter)
        bar.addStretch(1)
        self.tools = QWidget()
        tl = QHBoxLayout(self.tools)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(8)
        self.btn_select_all, self.btn_clear, self.btn_refresh = button("Select all"), button("Clear"), button("Refresh")
        for b in (self.btn_select_all, self.btn_clear, self.btn_refresh):
            tl.addWidget(b)
        bar.addWidget(self.tools)
        rl.addLayout(bar)
        rl.addSpacing(16)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        il = QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 10, 0)
        il.setSpacing(0)

        self.panel_signin = QWidget()                       # signed out: the app does not sign in by itself
        v = QVBoxLayout(self.panel_signin)
        v.setContentsMargins(0, 64, 0, 0)
        v.setSpacing(0)
        v.addWidget(label("Sign in to see your PIM roles", bold=True, px=16, align=CENTER))
        v.addSpacing(8)
        hint = fit_wrapped(label("You sign in with your admin account in the browser. Nothing is activated until you "
                                 "choose it.", muted=True, px=12, wrap=True, align=CENTER), 340)
        v.addWidget(hint, 0, CENTER)
        v.addSpacing(24)
        self.btn_signin = button("Sign in", "glow")
        self.btn_signin.setMinimumWidth(150)
        v.addWidget(self.btn_signin, 0, CENTER)
        il.addWidget(self.panel_signin)

        self.panel_loading = QWidget()                      # signing in / fetching the roles
        v = QVBoxLayout(self.panel_loading)
        v.setContentsMargins(0, 70, 0, 0)
        v.setSpacing(0)
        busy = QProgressBar()
        busy.setRange(0, 0)
        busy.setTextVisible(False)
        busy.setFixedWidth(240)
        v.addWidget(busy, 0, CENTER)
        self.loading_title = label(bold=True, align=CENTER)
        self.loading_text = fit_wrapped(label(muted=True, px=12, wrap=True, align=CENTER), 360)
        v.addSpacing(20)
        v.addWidget(self.loading_title, 0, CENTER)
        v.addSpacing(6)
        v.addWidget(self.loading_text, 0, CENTER)
        il.addWidget(self.panel_loading)

        self.empty = label(muted=True, wrap=True, align=CENTER)
        self.empty.setContentsMargins(30, 60, 30, 30)
        il.addWidget(self.empty)
        self.dir_header = label("Directory roles", bold=True)
        self.dir_box = QWidget()
        self.dir_flow = FlowLayout(self.dir_box)
        self.group_header = label("Groups", bold=True)
        self.group_box = QWidget()
        self.group_flow = FlowLayout(self.group_box)
        il.addWidget(self.dir_header)
        il.addSpacing(10)
        il.addWidget(self.dir_box)
        il.addSpacing(8)
        il.addWidget(self.group_header)
        il.addSpacing(10)
        il.addWidget(self.group_box)
        il.addStretch(1)
        self.scroll.setWidget(inner)
        rl.addWidget(self.scroll, 1)
        outer.addWidget(roles_card, 1)

        # activate card
        act = Card(accent=True)
        al = QVBoxLayout(act)
        al.setContentsMargins(20, 17, 20, 18)
        al.setSpacing(0)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        for col_i, text in enumerate(("Duration", "Justification", "Ticket number (optional)", "Ticket system")):
            grid.addWidget(label(text, muted=True, px=12), 0, col_i)
        self.duration = QComboBox()
        for h in (1, 2, 4, 8):
            self.duration.addItem(plural(h, "hour"), h)
        index = self.duration.findData(s.duration_hours)
        self.duration.setCurrentIndex(index if index >= 0 else 2)
        self.duration.setFixedWidth(130)
        self.justification = QLineEdit(s.justification)
        self.ticket = QLineEdit(s.default_ticket_number)
        self.ticket.setFixedWidth(130)
        self.ticket_system = QLineEdit(s.ticket_system)
        self.ticket_system.setFixedWidth(130)
        for col_i, w in enumerate((self.duration, self.justification, self.ticket, self.ticket_system)):
            w.setMinimumHeight(38)
            grid.addWidget(w, 1, col_i)
        grid.setColumnStretch(1, 1)
        al.addLayout(grid)
        al.addSpacing(18)

        sw = QHBoxLayout()
        sw.setSpacing(12)
        self.switch = Switch()
        self.switch.setChecked(self.auto_renew)
        sw.addWidget(self.switch, 0, Qt.AlignmentFlag.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.auto_label = label("", bold=True, wrap=True)
        self.auto_hint = label("", muted=True, px=11, wrap=True)
        self.refresh_auto_text()
        texts.addWidget(self.auto_label)
        texts.addWidget(self.auto_hint)
        hours = QHBoxLayout()
        hours.setSpacing(8)
        hours.setContentsMargins(0, 8, 0, 0)
        self.work_start_edit, self.work_end_edit = QLineEdit(s.work_start), QLineEdit(s.work_end)
        for edit, tip in ((self.work_start_edit, "Start of the working day, like 07:30. Automatic renewal switches itself on at this time."),
                          (self.work_end_edit, "End of the working day, like 16:30. Automatic renewal switches itself off at this time.")):
            edit.setFixedWidth(68)
            edit.setMinimumHeight(38)
            edit.setMaxLength(5)
            edit.setToolTip(tip)
            edit.editingFinished.connect(self.apply_work_hours)
        hours.addWidget(label("From", muted=True, px=11))
        hours.addWidget(self.work_start_edit)
        hours.addSpacing(8)
        hours.addWidget(label("Until", muted=True, px=11))
        hours.addWidget(self.work_end_edit)
        hours.addStretch(1)
        texts.addLayout(hours)
        sw.addLayout(texts, 1)
        al.addLayout(sw)
        al.addSpacing(12)

        mw = QHBoxLayout()
        mw.setSpacing(12)
        self.mute_switch = Switch()
        self.mute_switch.setChecked(s.mute_notifications)
        mw.addWidget(self.mute_switch, 0, Qt.AlignmentFlag.AlignVCenter)
        mtexts = QVBoxLayout()
        mtexts.setSpacing(0)
        mtexts.addWidget(label("Mute notifications", bold=True, wrap=True))
        mtexts.addWidget(label("No desktop pop-ups. Messages still show in the window.", muted=True, px=11, wrap=True))
        mw.addLayout(mtexts, 1)
        al.addLayout(mw)
        al.addSpacing(16)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)
        self.btn_excluded = button("Activate SecurityAdministrator")
        self.btn_all = button("Activate all")
        self.btn_selected = button("Activate selected", "glow")
        for b in (self.btn_excluded, self.btn_all, self.btn_selected):
            buttons.addWidget(b)
        al.addLayout(buttons)
        outer.addWidget(act)

        # messages (collapsible)
        msg = Card(radius=12, shadow=False)
        ml = QVBoxLayout(msg)
        ml.setContentsMargins(12, 1, 12, 0)
        ml.setSpacing(0)
        self.busy_bar = QProgressBar()
        self.busy_bar.setRange(0, 0)
        self.busy_bar.setTextVisible(False)
        self.busy_bar.hide()
        ml.addWidget(self.busy_bar)
        head_row = QHBoxLayout()
        head_row.setContentsMargins(4, 10, 4, 10)
        self.btn_messages = button("▸  Messages", "toggle")
        head_row.addWidget(self.btn_messages)
        head_row.addSpacing(14)
        self.message = ElidedLabel("")
        head_row.addWidget(self.message, 1)
        ml.addLayout(head_row)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(130)
        self.log_view.hide()
        ml.addWidget(self.log_view)
        outer.addWidget(msg)

        # footer
        foot = QHBoxLayout()
        self.btn_manual, self.btn_changelog = button("Manual", "link"), button("Changelog", "link")
        foot.addWidget(self.btn_manual)
        foot.addSpacing(22)
        foot.addWidget(self.btn_changelog)
        foot.addStretch(1)
        foot.addWidget(label("v%s%s" % (VERSION, " (demo)" if self.demo else ""), muted=True, px=12))
        outer.addLayout(foot)

        # wiring
        self.btn_signin.clicked.connect(self.sign_in)
        self.btn_refresh.clicked.connect(lambda: self.load_roles() if self.connected else self.sign_in())
        self.btn_select_all.clicked.connect(self.select_all)
        self.btn_clear.clicked.connect(self.clear_selection)
        self.btn_selected.clicked.connect(lambda: self.activate([r for r in self.roles if r.name in self.selected and not r.active]))
        self.btn_all.clicked.connect(lambda: self.activate([r for r in self.roles if not r.active and not r.excluded], all_=True))
        self.btn_excluded.clicked.connect(lambda: self.activate([r for r in self.roles if r.excluded and not r.active]))
        self.switch.clicked.connect(self.on_switch)
        self.mute_switch.clicked.connect(self.on_mute)
        self.btn_messages.clicked.connect(self.toggle_log)
        self.btn_manual.clicked.connect(lambda: self.show_doc("Manual", "MANUAL.md"))
        self.btn_changelog.clicked.connect(lambda: self.show_doc("Changelog", "CHANGELOG.md"))

    # ---------------------------------------------------------------------------- theme and small UI helpers
    def apply_theme(self, name, save=True):
        QApplication.instance().setStyleSheet(theme.set_theme(name))
        self.settings.theme = name
        if save:
            self.settings.save()
        self.btn_dark.setChecked(name == "dark")
        self.btn_light.setChecked(name == "light")
        path = resources.find(theme.current["logo"])
        pix = QPixmap(path) if path else QPixmap()
        if not pix.isNull():
            self.logo.setPixmap(pix.scaledToHeight(52, Qt.TransformationMode.SmoothTransformation))
        self._style_message()
        self._style_banner()
        for w in self.findChildren(QWidget):
            w.update()

    def set_pill(self, kind, text):
        self.dot.set_key(kind + "_ink")
        self.status_title.set_full_text(text)

    def _style_message(self):
        key = {"ok": "green_ink", "error": "red_ink", "warn": "amber_ink"}.get(self.message_kind, "muted")
        self.message.setStyleSheet("color: %s;" % theme.current[key])

    def _style_banner(self):
        p, kind = theme.current, ("red" if self.banner_kind == "error" else "amber")
        self.banner.setStyleSheet("QFrame#banner { background: %s; border: 1px solid %s; border-radius: 10px; }"
                                  "QLabel { color: %s; }" % (p[kind + "_tint"], p[kind + "_ink"], p[kind + "_ink"]))

    def set_message(self, text, kind):
        """kind: info (grey), ok (green), warn (amber banner), error (red banner)."""
        self.message_kind = kind
        self.message.set_full_text(text.split("\n")[0].strip())
        self._style_message()
        self.log_lines.insert(0, "%s  %s" % (datetime.now().strftime("%H:%M:%S"), text.replace("\n", "  |  ")))
        del self.log_lines[200:]
        self.log_view.setPlainText("\n".join(self.log_lines))
        if kind in ("error", "warn"):
            self.banner_kind = kind
            self.banner_text.setText(text)
            self._style_banner()
            self.banner.show()
        elif kind == "ok" or text.startswith(("Connecting", "Activating")):
            self.banner.hide()

    def toggle_log(self):
        show = not self.log_view.isVisible()
        self.log_view.setVisible(show)
        self.btn_messages.setText(("▾" if show else "▸") + "  Messages")

    def set_busy(self, busy):
        self.busy = busy
        self.busy_bar.setVisible(busy)
        self.update_state()

    def selected_hours(self):
        return self.duration.currentData() or 4

    def params(self):
        return {"justification": self.justification.text().strip() or "Admin work",
                "ticket_number": self.ticket.text().strip(), "ticket_system": self.ticket_system.text().strip()}

    def matches(self, role):
        q = self.filter.text().strip().lower()
        return not q or q in role.name.lower()

    def apply_filter(self):
        for r in self.roles:
            chip = self.chips.get(r.name)
            if chip:
                chip.setVisible(self.matches(r))
        self.dir_box.updateGeometry()
        self.group_box.updateGeometry()
        self.update_state()

    def update_state(self):
        ready = self.connected and not self.busy
        selected = [r for r in self.roles if r.name in self.selected and not r.active]
        eligible = [r for r in self.roles if not r.active and not r.excluded]
        active = [r for r in self.roles if r.active]
        self.btn_selected.setText("Activate selected (%d)" % len(selected) if selected else "Activate selected")
        self.btn_selected.setEnabled(ready and bool(selected))
        self.btn_all.setText("Activate all (%d)" % len(eligible) if eligible else "Activate all")
        self.btn_all.setEnabled(ready and bool(eligible))
        for b in (self.btn_select_all, self.btn_clear):
            b.setEnabled(ready)
        self.btn_refresh.setEnabled(not self.busy)
        self.btn_signin.setEnabled(not self.busy)

        # the role(s) that "Activate all" skips (excludeFromAll, default SecurityAdministrator) have their own button
        excluded = [r for r in self.roles if r.excluded]
        todo = [r for r in excluded if not r.active]
        self.btn_excluded.setVisible(bool(excluded))
        if excluded:
            hours = self.settings.excluded_duration_hours
            short = excluded[0].name
            for suffix in (" (Member)", " (Owner)"):
                if short.endswith(suffix):
                    short = short[:-len(suffix)]
            if not todo:
                text = "%s is active" % short if len(excluded) == 1 else "Excluded roles are active"
            else:
                text = ("Activate %s" % short if len(excluded) == 1 else "Activate %d excluded roles" % len(todo)) + " (%dh)" % hours
            self.btn_excluded.setText(text)
            self.btn_excluded.setEnabled(ready and bool(todo))
            names = ", ".join(r.name for r in excluded)
            self.btn_excluded.setToolTip("Activates %s for %d hours, the maximum of its PIM policy, whatever the Duration box "
                                         "says. Justification and ticket are the ones above. \"Activate all\" leaves it out "
                                         "on purpose." % (names, hours))
            self.btn_all.setToolTip("Activates every eligible role that is not active yet, except %s (use its own button)." % names)
        else:
            self.btn_all.setToolTip("Activates every eligible role that is not active yet.")

        self.count.set_full_text("%d eligible roles, %d active" % (len(self.roles), len(active)) if self.roles else "")
        if self.tray is not None:
            self.tray.setToolTip("%s - %d active" % (APP_NAME, len(active)) if active else APP_NAME)

        shown_dir = any(self.matches(r) for r in self.roles if not r.is_group)
        shown_grp = any(self.matches(r) for r in self.roles if r.is_group)
        self.dir_header.setVisible(shown_dir)
        self.dir_box.setVisible(shown_dir)
        self.group_header.setVisible(shown_grp)
        self.group_box.setVisible(shown_grp)

        loading = self.busy and not self.roles
        self.panel_loading.setVisible(loading)
        if loading:
            self.loading_title.setText("Loading your PIM roles" if self.connected else "Signing in")
            fit_wrapped(self.loading_text, 360,
                        "Getting your eligible roles from Microsoft Entra..." if self.connected else
                        "Demo mode: no real sign-in." if self.demo else
                        "Complete the sign-in in the browser window that opened. This window continues by itself.")
        self.panel_signin.setVisible(not self.connected and not self.busy and not self.roles)
        self.tools.setVisible(self.connected or bool(self.roles))
        if not self.roles:
            text = "" if loading or not self.connected else "No eligible PIM roles found for this account."
        else:
            text = "" if (shown_dir or shown_grp) else "No roles match the filter."
        self.empty.setText(text)
        self.empty.setVisible(bool(text))

    # ---------------------------------------------------------------------------- the role list
    def _clear_flow(self, flow):
        while flow.count():
            item = flow.takeAt(0)
            if item is not None and item.widget() is not None:
                item.widget().deleteLater()

    def rebuild_chips(self):
        self._clear_flow(self.dir_flow)
        self._clear_flow(self.group_flow)
        self.chips = {}
        for r in self.roles:
            chip = Chip(r.name, time_text(r), r.active, role_tip(r))
            chip.setChecked(r.name in self.selected and not r.active)
            chip.toggled.connect(lambda checked, n=r.name: self.on_chip_toggled(n, checked))
            (self.group_flow if r.is_group else self.dir_flow).addWidget(chip)
            chip.setVisible(self.matches(r))
            self.chips[r.name] = chip

    def on_chip_toggled(self, name, checked):
        (self.selected.add if checked else self.selected.discard)(name)
        self.update_state()

    def select_all(self):
        for r in self.roles:
            chip = self.chips.get(r.name)
            if chip and not r.active and not r.excluded and chip.isVisible():
                chip.setChecked(True)

    def clear_selection(self):
        for chip in self.chips.values():
            chip.setChecked(False)

    # ---------------------------------------------------------------------------- sign in and loading
    def ask_client_id(self):
        """First run: the app has no built-in app registration, so it asks for the client ID once. False = cancelled.
        Same themed dialog and buttons as the close question."""
        if self.demo or graph.client_id():
            return True
        dialog = QDialog(self)
        dialog.setWindowTitle(APP_NAME)
        dialog.setModal(True)
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.addWidget(label("Which app registration?", bold=True, px=17))
        lay.addSpacing(8)
        lay.addWidget(fit_wrapped(label(
            "Enter the Application (client) ID of your Entra app registration. It is remembered. "
            "The tenant is taken from the account you sign in with.", muted=True, wrap=True), 400))
        lay.addSpacing(16)
        box = QLineEdit()
        box.setPlaceholderText("00000000-0000-0000-0000-000000000000")
        box.setFixedWidth(400)
        box.setMinimumHeight(38)
        lay.addWidget(box)
        err = fit_wrapped(label("That is not a client ID. It looks like 00000000-0000-0000-0000-000000000000.", muted=True, wrap=True, px=12), 400)
        err.setVisible(False)
        lay.addWidget(err)
        lay.addSpacing(22)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addStretch(1)
        cancel, save = button("Cancel"), button("Save", "glow")
        result = {"value": None}

        def accept():
            if not graph.GUID_RE.match(box.text().strip()):
                err.setVisible(True)
                dialog.adjustSize()
                return
            result["value"] = box.text().strip()
            dialog.accept()
        cancel.clicked.connect(dialog.reject)
        save.clicked.connect(accept)
        box.returnPressed.connect(accept)
        save.setDefault(True)
        row.addWidget(cancel)
        row.addWidget(save)
        lay.addLayout(row)
        box.setFocus()
        dialog.exec()
        if not result["value"]:
            return False
        graph.save_client_id(result["value"])
        return True

    def sign_in(self):
        if self.busy:
            return
        if not self.ask_client_id():
            return
        self.connected = False
        self.roles, self.selected = [], set()
        self.rebuild_chips()
        self.set_busy(True)
        self.set_pill("amber", "Signing in")
        self.account.set_full_text("Complete the Microsoft sign-in in your browser...")
        self.set_message("Connecting to Microsoft Graph. A browser window opens for sign-in.", "info")

        def work():
            return self.client.sign_in(on_url=lambda url: self.log_signal.emit(
                "If the browser does not open, use this link: " + url))

        def done(account, error):
            if error is not None:
                self.account.set_full_text("Not signed in")
                self.set_pill("red", "Not connected")
                self.set_message(str(error), "error")
                self.set_busy(False)
                return
            self.connected = True
            self.account.set_full_text(account)
            self.set_pill("green", "Connected")
            self.set_message("Connected.", "ok")
            self.busy = False
            self.load_roles()
        self.bridge.run(work, done)

    def load_roles(self, after=None):
        self.set_busy(True)

        def done(result, error):
            if error is not None:
                self.set_message("Could not load roles: %s" % error, "error")
            else:
                roles, warnings = result
                keep = set(self.selected)
                self.roles = roles
                self.selected = set()
                for r in roles:
                    r.excluded = self.settings.is_excluded(r.name)
                    if r.name in keep and not r.active:
                        self.selected.add(r.name)
                self.rebuild_chips()
                for w in warnings:
                    self.set_message(w, "error")
            self.set_busy(False)
            if after:
                after()
        self.bridge.run(self.client.load_roles, done)

    # ---------------------------------------------------------------------------- manual activation
    def ask_activate_all(self, chosen, hours):
        """The confirmation for "Activate all", in the same style as the close question. True = go ahead."""
        dialog = QDialog(self)
        dialog.setWindowTitle(APP_NAME)
        dialog.setModal(True)
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.addWidget(label("Activate %s for %s?" % (plural(len(chosen), "role"), plural(hours, "hour")), bold=True, px=17))
        lay.addSpacing(10)
        shown = "\n".join(r.name for r in chosen[:15]) + ("\n..." if len(chosen) > 15 else "")
        lay.addWidget(fit_wrapped(label(shown, muted=True, wrap=True), 380))
        lay.addSpacing(6)
        lay.addWidget(fit_wrapped(label("Justification and ticket are the ones in the window.", muted=True, wrap=True, px=12), 380))
        lay.addSpacing(24)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addStretch(1)
        cancel, go = button("Cancel"), button("Activate all", "glow")
        cancel.clicked.connect(dialog.reject)
        go.clicked.connect(dialog.accept)
        go.setDefault(True)
        row.addWidget(cancel)
        row.addWidget(go)
        lay.addLayout(row)
        return dialog.exec() == QDialog.DialogCode.Accepted

    def activate(self, chosen, all_=False):
        if self.busy or not chosen:
            return
        just = self.justification.text().strip()
        if not just:
            self.set_message("Enter a justification first.", "error")
            self.justification.setFocus()
            return
        hours = self.selected_hours()
        if all_:
            if not self.ask_activate_all(chosen, hours):
                return
        self.settings.justification = just
        self.settings.ticket_system = self.ticket_system.text().strip()
        self.settings.duration_hours = hours
        self.settings.save()

        # the Duration box applies to normal roles; the excluded role(s) always get their own, shorter maximum
        by_hours = {}
        for r in chosen:
            by_hours.setdefault(self.settings.excluded_duration_hours if r.excluded else hours, []).append(r)
        groups, params = list(by_hours.items()), self.params()
        self.set_busy(True)
        self.set_message("Activating %s..." % plural(len(chosen), "role"), "info")

        def done(result, error):
            kind = "ok"
            if error is not None:
                summary, kind = "Activation failed: %s" % error, "error"
            else:
                parts, results = [], []
                for h, rs in result:
                    ok_here = sum(1 for x in rs if x["status"] == "Success")
                    if ok_here:
                        parts.append("%d activated for %s" % (ok_here, plural(h, "hour")))
                    results.extend(rs)
                failed = [x for x in results if x["status"] != "Success"]
                summary = (", ".join(parts) if parts else "0 activated") + (", %d failed." % len(failed) if failed else ".")
                for x in failed[:6]:
                    summary += "\n%s: %s" % (x["role"], x["reason"] or x["error"])
                if failed:
                    kind = "warn" if len(failed) < len(results) else "error"
                self.selected -= {r.name for r in chosen}
            self.busy = False
            self.load_roles(after=lambda: self.set_message(summary, kind))
        self.bridge.run(lambda: activate_groups(self.client, groups, params, False), done)

    # ---------------------------------------------------------------------------- automatic renewal and reminders
    def refresh_auto_text(self):
        s = self.settings
        self.auto_label.setText("Re-activate automatically, %s - %s" % (s.work_start, s.work_end))
        self.auto_hint.setText("Switches itself on at %s. Activates roles again after they expire, for the Duration or fewer "
                               "hours so it ends around %s. Switches itself off at %s." % (s.work_start, s.work_end, s.work_end))

    def apply_work_hours(self):
        """The working hours (automatic renewal) are editable in the window; invalid input goes back to the saved values."""
        s = self.settings
        hours = S.validate_hours(self.work_start_edit.text(), self.work_end_edit.text())
        if hours is None:
            self.work_start_edit.setText(s.work_start)
            self.work_end_edit.setText(s.work_end)
            self.set_message("Working hours must look like 07:30 and 16:30, and the end must be after the start.", "warn")
            return
        self.work_start_edit.setText(hours[0])
        self.work_end_edit.setText(hours[1])
        if hours == (s.work_start, s.work_end):
            return
        s.work_start, s.work_end = hours
        s.save()
        self.refresh_auto_text()
        self.set_message("Working hours for automatic renewal are now %s - %s." % hours, "info")

    def on_switch(self, checked):
        if checked and not self.settings.in_work_hours(S.now()):
            self.switch.setChecked(False)
            self.set_message("Automatic renewal only works during working hours (%s - %s) and switches itself off at %s. "
                             "You can still activate roles by hand." % (self.settings.work_start, self.settings.work_end,
                                                                          self.settings.work_end), "warn")
            return
        self.auto_renew = checked
        self.settings.auto_renew = checked
        self.settings.auto_renew_day = S.today() if checked else ""
        self.settings.auto_renew_off_day = "" if checked else S.today()     # switched off by hand: not switched on again today
        self.settings.save()
        if not checked:
            self.scheduler.pending.clear()
        self.set_message("Automatic renewal is on until %s: roles that are active now are activated again after they have "
                         "expired, for as many hours as are left in the working day." % self.settings.work_end if checked
                         else "Automatic renewal is off.", "info")

    def on_mute(self, checked):
        self.settings.mute_notifications = checked
        self.settings.save()
        self.set_message("Notifications are muted. Messages still show here." if checked else "Notifications are on.", "info")

    def auto_renew_on(self):
        """The working day has started: the switch turns itself on (unless it was switched off by hand today)."""
        self.auto_renew = True
        self.switch.setChecked(True)
        self.settings.auto_renew = True
        self.settings.auto_renew_day = S.today()
        self.settings.save()
        self.notify("Automatic re-activation is on until %s: roles that are active now are activated again after they have "
                    "expired. Switch it off if you do not want that today." % self.settings.work_end, "ok")

    def on_tick(self):
        now = datetime.now()
        for r in self.roles:                                  # countdown, and roles that have run out
            if r.active and r.until is not None and r.until <= now:
                r.active, r.until = False, None
            chip = self.chips.get(r.name)
            if chip:
                chip.update_state(time_text(r), r.active, role_tip(r))
        for action in self.scheduler.tick(self.roles, now, S.now(), self.auto_renew, self.connected, self.busy):
            kind = action[0]
            if kind == "enable":
                self.auto_renew_on()
            elif kind == "off":
                self.auto_renew_off(action[1])
            elif kind == "reactivate":
                self.reactivate_expired()
            elif kind == "remind":
                self.notify("Your PIM roles expire in %s. Activate them again if you still need them." %
                            plural(action[1], "minute"), "warn")
        self.update_state()

    def auto_renew_off(self, minutes):
        """The end of the working day (or a new day): the switch turns itself off."""
        if not self.auto_renew:
            return
        self.auto_renew = False
        self.switch.setChecked(False)
        self.settings.auto_renew = False
        self.settings.save()
        extra = " Your PIM roles expire in %s." % plural(minutes, "minute") if minutes else ""
        self.notify("Working hours are over (%s): automatic renewal is switched off. Roles that expire now are not renewed; "
                    "switch it on again tomorrow. You can still activate roles by hand.%s" % (self.settings.work_end, extra),
                    "warn")

    def _renew_groups(self, roles):
        by_hours = {}
        for r in roles:
            by_hours.setdefault(renew.auto_hours(self.settings, self.selected_hours(), r.excluded), []).append(r)
        return list(by_hours.items())

    @staticmethod
    def _flatten(result):
        done, failed, error = [], [], None
        for _hours, rs in result:
            for x in rs:
                if x["status"] == "Success":
                    done.append(x["role"])
                else:
                    failed.append(x["role"])
                    error = x["reason"] or x["error"]
        return done, failed, error

    def reactivate_expired(self):
        if self.busy:
            return
        self.busy = False

        def after_load():
            again = [r for r in self.roles if not r.active and r.name in self.scheduler.pending]
            self.scheduler.pending -= {r.name for r in self.roles if r.active}
            if not again:
                return
            for_text = renew.for_text(self.settings, self.selected_hours(), again)
            groups, params = self._renew_groups(again), self.params()
            self.set_busy(True)
            self.set_message("Re-activating %s automatically..." % plural(len(again), "role"), "info")

            def done(result, error):
                if error is not None:
                    dn, failed, err = [], [r.name for r in again], str(error)
                else:
                    dn, failed, err = self._flatten(result)
                # a role that has just expired can still count as assigned for a minute: up to 4 attempts, 45 s apart
                gave_up = self.scheduler.attempt_finished([r.name for r in again], dn)
                self.busy = False

                def notify():
                    if not failed:
                        self.notify("%s re-activated automatically%s" % (plural(len(dn), "role"), for_text), "ok")
                    elif gave_up:
                        self.notify("%d re-activated, %d failed: %s (%s)." % (len(dn), len(gave_up), ", ".join(gave_up[:4]), err),
                                    "warn")
                    elif dn:
                        self.notify("%d re-activated; %d will be tried again in a minute." % (len(dn), len(failed)), "info")
                    else:
                        self.set_message("Re-activation did not work yet (%s); trying again in a minute." % err, "info")
                self.load_roles(after=notify)
            self.bridge.run(lambda: activate_groups(self.client, groups, params, False), done)
        self.load_roles(after=after_load)

    # ---------------------------------------------------------------------------- tray, notifications, closing
    def _init_tray(self, tries_left=20):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            # a shell such as Caelestia / Quickshell may register its tray after the app has started: look again
            if tries_left > 0:
                QTimer.singleShot(3000, lambda: self._init_tray(tries_left - 1))
            return
        self.tray = QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu()
        menu.addAction("Open PIM Activator").triggered.connect(self.restore)
        menu.addAction("Exit").triggered.connect(self.quit_app)
        self.tray.setContextMenu(menu)
        self._tray_menu = menu
        self.tray.activated.connect(self._tray_activated)
        self.tray.messageClicked.connect(self.restore)
        self.tray.setVisible(True)                             # always shown, as in other tray apps

    def _tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.restore()

    def balloon(self, text, warning):
        """A desktop notification: a tray balloon (the icon has to exist while it is shown), else notify-send (osascript on macOS)."""
        if self.tray is not None:
            self.tray.showMessage(APP_NAME, text + " Click to open the app.",
                                  QSystemTrayIcon.MessageIcon.Warning if warning else QSystemTrayIcon.MessageIcon.Information,
                                  10000)
            return
        def run():
            try:
                subprocess.run(notify_command(text), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            except (OSError, subprocess.SubprocessError):
                pass
        threading.Thread(target=run, daemon=True).start()

    def notify(self, text, kind):
        self.set_message(text, kind)
        if self.settings.mute_notifications:                  # muted: the message still shows in the window
            return
        self.balloon(text.split("\n")[0], kind != "ok")

    def hide_to_tray(self, balloon=True):
        self.tray.setVisible(True)
        self.hide()
        if balloon and not self.settings.mute_notifications:
            self.tray.showMessage(APP_NAME, "Still running in the %s. Click the icon to open it." % TRAY_NAME,
                                  QSystemTrayIcon.MessageIcon.Information, 2000)

    def restore(self):
        self.bring_to_front()

    def bring_to_front(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def quit_app(self):
        self.exiting = True
        self.close()

    def changeEvent(self, event):
        if event.type() == QEvent.Type.WindowStateChange and self.isMinimized() and self.tray is not None and not self.exiting:
            QTimer.singleShot(0, self.hide_to_tray)           # minimize -> system tray
        super().changeEvent(event)

    def ask_close(self):
        """'tray', 'exit' or None (cancel)."""
        dialog = QDialog(self)
        dialog.setWindowTitle(APP_NAME)
        dialog.setModal(True)
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.addWidget(label("Close PIM Activator?", bold=True, px=17))
        lay.addSpacing(8)
        text = fit_wrapped(label("Keep it running in the %s, or close the app completely?" % TRAY_NAME, muted=True, wrap=True), 380)
        lay.addWidget(text)
        lay.addSpacing(24)
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addStretch(1)
        cancel, close, keep = button("Cancel"), button("Close app"), button("Keep in %s" % TRAY_NAME, "glow")
        result = {"value": None}

        def choose(value):
            result["value"] = value
            dialog.accept()
        cancel.clicked.connect(dialog.reject)
        close.clicked.connect(lambda: choose("exit"))
        keep.clicked.connect(lambda: choose("tray"))
        keep.setDefault(True)
        for b in (cancel, close, keep):
            row.addWidget(b)
        lay.addLayout(row)
        dialog.exec()
        return result["value"]

    def closeEvent(self, event):
        if not self.exiting:
            if self.tray is None:                              # no tray on this desktop: closing quits
                self.exiting = True
            else:
                choice = self.ask_close()
                if choice == "tray":
                    event.ignore()
                    self.hide_to_tray(True)
                    return
                if choice is None:
                    event.ignore()
                    return
                self.exiting = True
        self.settings.justification = self.justification.text()
        self.settings.ticket_system = self.ticket_system.text()
        self.settings.duration_hours = self.selected_hours()
        self.settings.save()
        if self.tray is not None:
            self.tray.setVisible(False)
        event.accept()
        QApplication.instance().quit()

    # ---------------------------------------------------------------------------- manual / changelog
    def show_doc(self, title, filename):
        dialog = QDialog(self)
        dialog.setWindowTitle("%s - %s" % (APP_NAME, title))
        dialog.resize(760, 640)
        lay = QVBoxLayout(dialog)
        lay.setContentsMargins(26, 20, 26, 20)
        view = QTextBrowser()
        view.setOpenExternalLinks(True)
        text = resources.read_text(filename, "%s not found." % title)
        view.setMarkdown(text) if filename.lower().endswith(".md") else view.setPlainText(text)
        lay.addWidget(view)
        dialog.setModal(False)
        dialog.show()
        self._docs.append(dialog)
