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
"""The expiry logic: reminder, automatic renewal, durations and the end-of-day switch-off.

Pure Python (no Qt), so it can be tested without a screen. The interface calls Scheduler.tick() every 15 seconds and
carries out the actions it returns. Behaviour is the same as the Windows edition (1.8.4).
"""
import math
from datetime import timedelta

from . import settings as settings_mod


def auto_hours(settings, selected_hours, excluded, clock=None):
    """How long an automatic renewal lasts: the Duration box, but no more than the hours left in the working day, counted
    up to the next whole hour, so it ends around the end of the day. With the end at 16:30: 12:30-13:29 -> 4 h,
    13:30-14:29 -> 3 h, 14:30-15:29 -> 2 h, 15:30-16:29 -> 1 h. The excluded role (SecurityAdministrator) also keeps its
    own maximum."""
    clock = clock or settings_mod.now()
    minutes_left = settings.work_end_min - (clock.hour * 60 + clock.minute)
    left = max(1, (minutes_left + 59) // 60)
    hours = min(selected_hours, left)
    return min(hours, settings.excluded_duration_hours) if excluded else hours


def soon_roles(roles, now, minutes=5):
    """Active roles that expire within the next `minutes`."""
    limit = now + timedelta(minutes=minutes)
    return [r for r in roles if r.active and r.until is not None and now < r.until <= limit]


def minutes_until(roles, now):
    return int(math.ceil(min((r.until - now).total_seconds() for r in roles) / 60.0))


REACTIVATE_GAP = 45     # seconds between re-activation attempts
MAX_TRIES = 4


class Scheduler:
    """Decides what to do on each tick. Actions are tuples:
         ("enable",)             the working day has started and the switch was not turned off by hand today: turn it on
         ("off", minutes_or_0)   the end of the working day (or a new day): turn the auto-renew switch off
         ("reactivate",)         roles that were active with the switch on have expired: activate them again (up to 4 attempts)
         ("remind", minutes)     5 minutes before expiry with the switch off: one general reminder
       With the switch on nothing happens before expiry (no extension).
    """

    def __init__(self, settings):
        self.settings = settings
        self.reminded = False
        self.pending = set()      # names of roles to re-activate once they have expired
        self.tries = {}           # name -> failed re-activation attempts so far
        self.last_reactivate = None

    def tick(self, roles, now, clock, auto_on, connected, busy):
        actions = []
        s = self.settings
        soon = soon_roles(roles, now)

        if auto_on and (not s.in_work_hours(clock) or s.auto_renew_day != settings_mod.today()):
            actions.append(("off", minutes_until(soon, now) if soon else 0))
            auto_on = False
            self.pending.clear()
            if soon:
                self.reminded = True
        elif (not auto_on and s.in_work_hours(clock) and s.auto_renew_day != settings_mod.today()
              and s.auto_renew_off_day != settings_mod.today()):
            actions.append(("enable",))      # a new working day has started (07:30): switch on by itself
            auto_on = True

        # Auto-renew never extends: every role that is active while the switch is on is remembered, and once it has
        # expired it is activated again (all remembered roles that have expired, in one go).
        if auto_on and connected:
            self.pending.update(r.name for r in roles if r.active)
        near_end = any(r.active and r.name in self.pending and r.until is not None
                       and (r.until - now).total_seconds() <= 60 for r in roles)
        if auto_on and connected and not busy and not near_end and any(
                (not r.active) and r.name in self.pending for r in roles) and (
                self.last_reactivate is None or (now - self.last_reactivate).total_seconds() >= REACTIVATE_GAP):
            self.last_reactivate = now
            actions.append(("reactivate",))

        if not soon:
            self.reminded = False
            return actions
        if self.reminded or not connected:
            return actions
        self.reminded = True

        if not auto_on:
            actions.append(("remind", minutes_until(soon, now)))
        return actions

    def attempt_finished(self, tried, done):
        """After a re-activation attempt for the roles in `tried` (`done` = the ones that worked). A role that has just expired can
        still count as assigned for a minute, so a failed role is tried again, up to MAX_TRIES times. Returns the names given up on."""
        gave_up = []
        for name in tried:
            n = self.tries.get(name, 0) + 1
            if name in done or n >= MAX_TRIES:
                self.pending.discard(name)
                self.tries.pop(name, None)
                if name not in done:
                    gave_up.append(name)
            else:
                self.tries[name] = n
        return gave_up


def for_text(settings, selected_hours, roles, now=None):
    """' for N hours (until about HH:MM).' when all the roles got the same duration, else '.'"""
    now = now or settings_mod.now()
    durations = sorted({auto_hours(settings, selected_hours, r.excluded) for r in roles})
    if len(durations) == 1:
        h = durations[0]
        until = (now + timedelta(hours=h)).strftime("%H:%M")
        return " for %d %s (until about %s)." % (h, "hour" if h == 1 else "hours", until)
    return "."
