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
"""Settings, the working-day clock and the excluded-role rule.

Same keys and meaning as the Windows edition's settings.json, so the two can be compared easily.
Stored in ~/.config/pim-activator/settings.json (or $XDG_CONFIG_HOME, or $PIM_CONFIG_DIR for tests); on macOS in
~/Library/Application Support/PIM Activator/settings.json.
"""
import fnmatch
import json
import os
import re
import sys
from datetime import date, datetime, time

DEFAULT_START = "07:30"
DEFAULT_END = "16:30"


def config_dir():
    override = os.environ.get("PIM_CONFIG_DIR")
    if override:
        return override
    if sys.platform == "darwin":                  # the macOS edition runs this same code
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "PIM Activator")
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "pim-activator")


def settings_path():
    return os.path.join(config_dir(), "settings.json")


def now():
    """'Now' for the working-hours logic. Test hook: PIM_FAKE_NOW=14:30 pretends it is that time of day, today."""
    fake = (os.environ.get("PIM_FAKE_NOW") or "").strip()
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", fake)
    if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
        return datetime.combine(date.today(), time(int(m.group(1)), int(m.group(2))))
    return datetime.now()


def today():
    return now().strftime("%Y-%m-%d")


def parse_hhmm(text, default):
    """'07:30' -> minutes since midnight; anything invalid -> the default (also given as 'HH:MM')."""
    for candidate in (text, default):
        m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(candidate or ""))
        if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            return int(m.group(1)) * 60 + int(m.group(2))
    return 0


def validate_hours(start_text, end_text):
    """Both fields must be HH:MM and the end must be after the start. Returns ('07:30', '16:30') or None."""
    pattern = r"\s*\d{1,2}:\d{2}\s*"
    if not (re.fullmatch(pattern, str(start_text)) and re.fullmatch(pattern, str(end_text))):
        return None
    start, end = parse_hhmm(start_text, "00:00"), parse_hhmm(end_text, "00:00")
    h1, m1 = [int(x) for x in str(start_text).strip().split(":")]
    h2, m2 = [int(x) for x in str(end_text).strip().split(":")]
    if h1 > 23 or m1 > 59 or h2 > 23 or m2 > 59 or end <= start:
        return None
    return fmt_hhmm(start), fmt_hhmm(end)


def fmt_hhmm(minutes):
    return "%02d:%02d" % (minutes // 60, minutes % 60)


class Settings:
    def __init__(self):
        self.theme = "dark"
        self.duration_hours = 4
        self.justification = "Admin work"
        self.ticket_system = "Ticketsystem"
        self.default_ticket_number = "12345"
        self.auto_renew = False
        self.auto_renew_day = ""            # the day the switch was turned on: it is only valid that day
        self.auto_renew_off_day = ""        # the day the user switched it off by hand: it does not switch itself on again that day
        self.mute_notifications = False     # no desktop pop-ups; messages still show in the window
        self.excluded_duration_hours = 2    # roles in exclude_from_all (SecurityAdministrator): their PIM maximum
        self.work_start = DEFAULT_START
        self.work_end = DEFAULT_END
        self.exclude_from_all = ["SecurityAdministrator*"]
        self.window_buttons = "auto"        # own minimize/maximize/close buttons: auto (Wayland without KDE), on, off

    # ---- working day
    @property
    def work_start_min(self):
        return parse_hhmm(self.work_start, DEFAULT_START)

    @property
    def work_end_min(self):
        return parse_hhmm(self.work_end, DEFAULT_END)

    def in_work_hours(self, dt):
        """From the start up to (not including) the end. Only automatic renewal is tied to this, never manual activation."""
        minutes = dt.hour * 60 + dt.minute
        return self.work_start_min <= minutes < self.work_end_min

    # ---- excluded roles
    def is_excluded(self, role_name):
        return any(fnmatch.fnmatchcase(role_name.lower(), pat.lower()) for pat in self.exclude_from_all)

    # ---- load / save
    @classmethod
    def load(cls, path=None):
        s = cls()
        try:
            with open(path or settings_path(), "r", encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return s
        if not isinstance(d, dict):
            return s

        if d.get("theme") in ("dark", "light"):
            s.theme = d["theme"]
        h = _int(d.get("durationHours"))
        if h and 1 <= h <= 24:
            s.duration_hours = h
        if isinstance(d.get("justification"), str):
            s.justification = d["justification"]
        if isinstance(d.get("ticketSystem"), str) and d["ticketSystem"]:
            s.ticket_system = d["ticketSystem"]
        if isinstance(d.get("defaultTicketNumber"), str):
            s.default_ticket_number = d["defaultTicketNumber"]
        e = _int(d.get("excludedDurationHours"))
        if e and 1 <= e <= 24:
            s.excluded_duration_hours = e
        if isinstance(d.get("workStart"), str):
            s.work_start = d["workStart"]
        if isinstance(d.get("workEnd"), str):
            s.work_end = d["workEnd"]
        if isinstance(d.get("excludeFromAll"), list):
            s.exclude_from_all = [str(x) for x in d["excludeFromAll"] if str(x)]
        if d.get("windowButtons") in ("auto", "on", "off"):
            s.window_buttons = d["windowButtons"]

        # normalise to HH:MM; an end that is not after the start falls back to the defaults
        start, end = s.work_start_min, s.work_end_min
        if end <= start:
            start, end = parse_hhmm(DEFAULT_START, "00:00"), parse_hhmm(DEFAULT_END, "00:00")
        s.work_start, s.work_end = fmt_hhmm(start), fmt_hhmm(end)

        # the auto-renew switch is for one working day: off on another day, and off outside working hours
        s.auto_renew = d.get("autoRenew") is True
        s.auto_renew_day = d.get("autoRenewDay") if isinstance(d.get("autoRenewDay"), str) else ""
        if s.auto_renew and (s.auto_renew_day != today() or not s.in_work_hours(now())):
            s.auto_renew = False
        s.auto_renew_off_day = d.get("autoRenewOffDay") if isinstance(d.get("autoRenewOffDay"), str) else ""
        s.mute_notifications = d.get("muteNotifications") is True
        return s

    def save(self, path=None):
        path = path or settings_path()
        data = {
            "theme": self.theme,
            "durationHours": self.duration_hours,
            "justification": self.justification,
            "ticketSystem": self.ticket_system,
            "defaultTicketNumber": self.default_ticket_number,
            "autoRenew": self.auto_renew,
            "excludedDurationHours": self.excluded_duration_hours,
            "workStart": self.work_start,
            "workEnd": self.work_end,
            "workHoursVersion": 2,
            "autoRenewDay": self.auto_renew_day,
            "autoRenewOffDay": self.auto_renew_off_day,
            "muteNotifications": self.mute_notifications,
            "excludeFromAll": self.exclude_from_all,
            "windowButtons": self.window_buttons,
        }
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, path)
        except OSError:
            pass


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
