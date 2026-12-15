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
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pim_activator import VERSION, renew, settings as S          # noqa: E402
from pim_activator.graph import Role                            # noqa: E402


def at(hhmm):
    h, m = hhmm.split(":")
    return datetime.now().replace(hour=int(h), minute=int(m), second=0, microsecond=0)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.environ["PIM_CONFIG_DIR"] = self.dir.name
        os.environ.pop("PIM_FAKE_NOW", None)

    def tearDown(self):
        os.environ.pop("PIM_CONFIG_DIR", None)
        os.environ.pop("PIM_FAKE_NOW", None)
        self.dir.cleanup()

    def test_version_files_agree(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "VERSION")) as f:
            self.assertEqual(f.read().strip(), VERSION)

    def test_defaults(self):
        s = S.Settings.load()
        self.assertEqual((s.work_start, s.work_end), ("07:30", "16:30"))
        self.assertEqual((s.duration_hours, s.ticket_system, s.default_ticket_number), (4, "Ticketsystem", "12345"))
        self.assertEqual(s.excluded_duration_hours, 2)
        self.assertFalse(s.auto_renew)

    def test_working_day_edges(self):
        s = S.Settings()
        self.assertFalse(s.in_work_hours(at("07:29")))
        self.assertTrue(s.in_work_hours(at("07:30")))
        self.assertTrue(s.in_work_hours(at("16:29")))
        self.assertFalse(s.in_work_hours(at("16:30")))
        self.assertFalse(s.in_work_hours(at("18:00")))

    def test_round_trip_and_same_keys_as_windows(self):
        s = S.Settings()
        s.theme, s.duration_hours, s.justification = "light", 2, "Patching"
        s.save()
        with open(S.settings_path()) as f:
            keys = set(json.load(f))
        for k in ("theme", "durationHours", "justification", "ticketSystem", "defaultTicketNumber", "autoRenew",
                  "excludedDurationHours", "workStart", "workEnd", "workHoursVersion", "autoRenewDay", "excludeFromAll"):
            self.assertIn(k, keys)
        t = S.Settings.load()
        self.assertEqual((t.theme, t.duration_hours, t.justification), ("light", 2, "Patching"))

    def test_bad_hours_fall_back(self):
        with open(S.settings_path(), "w") as f:
            json.dump({"workStart": "18:00", "workEnd": "09:00"}, f)
        s = S.Settings.load()
        self.assertEqual((s.work_start, s.work_end), ("07:30", "16:30"))
        with open(S.settings_path(), "w") as f:
            json.dump({"workStart": "06:00", "workEnd": "17:15"}, f)
        s = S.Settings.load()
        self.assertEqual((s.work_start, s.work_end), ("06:00", "17:15"))

    def test_auto_renew_is_for_one_day_and_working_hours(self):
        def write(day, on=True):
            with open(S.settings_path(), "w") as f:
                json.dump({"autoRenew": on, "autoRenewDay": day}, f)

        os.environ["PIM_FAKE_NOW"] = "10:00"
        write(S.today())
        self.assertTrue(S.Settings.load().auto_renew)                 # today, inside working hours
        write("2000-01-01")
        self.assertFalse(S.Settings.load().auto_renew)                # left on from another day
        os.environ["PIM_FAKE_NOW"] = "16:30"
        write(S.today())
        self.assertFalse(S.Settings.load().auto_renew)                # outside working hours at start
        os.environ["PIM_FAKE_NOW"] = "16:29"
        write(S.today())
        self.assertTrue(S.Settings.load().auto_renew)

    def test_excluded_pattern(self):
        s = S.Settings()
        self.assertTrue(s.is_excluded("SecurityAdministrator (Member)"))
        self.assertTrue(s.is_excluded("securityadministrator (member)"))
        self.assertFalse(s.is_excluded("Security Administrator"))     # the directory role has a space: not skipped
        self.assertFalse(s.is_excluded("Global Reader"))

    def test_fake_clock(self):
        os.environ["PIM_FAKE_NOW"] = "14:30"
        self.assertEqual((S.now().hour, S.now().minute), (14, 30))


class RenewTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.environ["PIM_CONFIG_DIR"] = self.dir.name
        os.environ["PIM_FAKE_NOW"] = "10:00"
        self.s = S.Settings()
        self.s.auto_renew_day = S.today()

    def tearDown(self):
        os.environ.pop("PIM_CONFIG_DIR", None)
        os.environ.pop("PIM_FAKE_NOW", None)
        self.dir.cleanup()

    def test_auto_hours_table(self):
        table = {"07:30": 4, "12:00": 4, "12:30": 4, "12:29": 4, "13:29": 4, "13:30": 3, "14:29": 3, "14:30": 2,
                 "15:29": 2, "15:30": 1, "16:10": 1, "16:29": 1}
        for hhmm, hours in table.items():
            self.assertEqual(renew.auto_hours(self.s, 4, False, at(hhmm)), hours, hhmm)

    def test_auto_hours_respects_box_and_excluded_maximum(self):
        self.assertEqual(renew.auto_hours(self.s, 2, False, at("09:00")), 2)        # the box is the upper limit
        self.assertEqual(renew.auto_hours(self.s, 8, False, at("09:00")), 8)
        self.assertEqual(renew.auto_hours(self.s, 4, True, at("09:00")), 2)         # SecurityAdministrator: 2 h
        self.assertEqual(renew.auto_hours(self.s, 4, True, at("15:40")), 1)         # less late in the day
        self.assertEqual(renew.auto_hours(self.s, 4, False, at("08:00")), 4)

    def test_auto_hours_with_the_old_16_00_end(self):
        self.s.work_end = "16:00"
        self.assertEqual(renew.auto_hours(self.s, 4, False, at("14:00")), 2)
        self.assertEqual(renew.auto_hours(self.s, 4, False, at("14:59")), 2)
        self.assertEqual(renew.auto_hours(self.s, 4, False, at("15:00")), 1)
        self.assertEqual(renew.auto_hours(self.s, 4, False, at("15:59")), 1)

    def roles(self, minutes_left=3, active=True):
        now = datetime.now()
        # half a minute less than a whole number of minutes, so rounding up gives exactly `minutes_left`
        r = Role("Global Reader", "DirectoryRole", active=active,
                 until=now + timedelta(minutes=minutes_left - 0.5) if active else None)
        return [r, Role("Teams Administrator", "DirectoryRole")]

    def test_reminder_once_when_switch_is_off(self):
        sch, now, roles = renew.Scheduler(self.s), datetime.now(), self.roles()
        acts = sch.tick(roles, now, S.now(), False, True, False)
        self.assertEqual([a[0] for a in acts], ["remind"])
        self.assertEqual(acts[0][1], 3)
        self.assertEqual(sch.tick(roles, now, S.now(), False, True, False), [])        # not again
        sch.tick(self.roles(60), now, S.now(), False, True, False)                     # nothing soon: re-arms
        self.assertEqual([a[0] for a in sch.tick(roles, now, S.now(), False, True, False)], ["remind"])

    def test_switch_on_does_not_extend_before_expiry(self):
        sch, now, roles = renew.Scheduler(self.s), datetime.now(), self.roles()
        self.assertEqual(sch.tick(roles, now, S.now(), True, True, False), [])          # 3 minutes left: nothing
        self.assertIn(roles[0].name, sch.pending)                                       # but it is remembered

    def test_all_remembered_roles_are_reactivated_together_after_they_expire(self):
        sch, now = renew.Scheduler(self.s), datetime.now()
        names = ["A", "B", "C"]
        active = [Role(n, "DirectoryRole", active=True, until=now + timedelta(hours=1)) for n in names]
        self.assertEqual(sch.tick(active, now, S.now(), True, True, False), [])
        self.assertEqual(sch.pending, set(names))
        # one has 30 s left: wait for it, the others are not done separately
        almost = [Role("A", "DirectoryRole", active=True, until=now + timedelta(seconds=30))] + [
            Role(n, "DirectoryRole", active=False) for n in names[1:]]
        self.assertEqual(sch.tick(almost, now, S.now(), True, True, False), [])
        expired = [Role(n, "DirectoryRole", active=False) for n in names]
        self.assertEqual(sch.tick(expired, now, S.now(), True, True, False), [("reactivate",)])

    def test_nothing_when_not_connected(self):
        sch = renew.Scheduler(self.s)
        self.assertEqual(sch.tick(self.roles(), datetime.now(), S.now(), True, False, False), [])

    def test_switch_off_at_the_end_of_the_day_with_combined_notice(self):
        os.environ["PIM_FAKE_NOW"] = "16:30"
        sch, now = renew.Scheduler(self.s), datetime.now()
        acts = sch.tick(self.roles(), now, S.now(), True, True, False)
        self.assertEqual([a[0] for a in acts], ["off"])                 # no separate reminder or renewal
        self.assertEqual(acts[0][1], 3)
        # nothing is renewed once it is off, and no second message for the same role
        self.assertEqual(sch.tick(self.roles(), now, S.now(), False, True, False), [])

    def test_switch_turns_itself_on_from_the_start_of_the_working_day(self):
        self.s.auto_renew_day = ""
        sch, now = renew.Scheduler(self.s), datetime.now()
        os.environ["PIM_FAKE_NOW"] = "07:29"
        self.assertEqual(sch.tick(self.roles(60), now, S.now(), False, True, False), [])
        os.environ["PIM_FAKE_NOW"] = "07:30"
        self.assertEqual(sch.tick(self.roles(60), now, S.now(), False, True, False), [("enable",)])
        os.environ["PIM_FAKE_NOW"] = "16:30"
        self.assertEqual(sch.tick(self.roles(60), now, S.now(), False, True, False), [])      # not after the end of the day
        os.environ["PIM_FAKE_NOW"] = "10:00"
        self.s.auto_renew_off_day = S.today()                                                 # switched off by hand today
        self.assertEqual(sch.tick(self.roles(60), now, S.now(), False, True, False), [])
        self.s.auto_renew_off_day = "2000-01-01"                                              # an earlier day does not count
        self.assertEqual(sch.tick(self.roles(60), now, S.now(), False, True, False), [("enable",)])
        self.s.auto_renew_day = S.today()                                                     # already on today
        self.assertEqual(sch.tick(self.roles(60), now, S.now(), False, True, False), [])

    def test_mute_and_off_day_are_saved(self):
        s = S.Settings()
        s.mute_notifications, s.auto_renew_off_day = True, "2026-11-05"
        s.save()
        t = S.Settings.load()
        self.assertTrue(t.mute_notifications)
        self.assertEqual(t.auto_renew_off_day, "2026-11-05")
        self.assertFalse(S.Settings().mute_notifications)

    def test_switch_off_from_another_day(self):
        self.s.auto_renew_day = "2000-01-01"
        acts = renew.Scheduler(self.s).tick(self.roles(60), datetime.now(), S.now(), True, True, False)
        self.assertEqual(acts, [("off", 0)])

    def test_reactivate_after_extend_failed(self):
        sch, now = renew.Scheduler(self.s), datetime.now()
        sch.pending.add("Global Reader")
        expired = [Role("Global Reader", "DirectoryRole", active=False)]
        self.assertEqual(sch.tick(expired, now, S.now(), True, True, False), [("reactivate",)])
        self.assertEqual(sch.tick(expired, now, S.now(), True, True, True), [])         # busy: wait
        self.assertEqual(sch.tick(expired, now, S.now(), False, True, False), [])       # switch off: never

    def test_reactivation_is_tried_again_a_few_times_with_a_gap(self):
        sch, now = renew.Scheduler(self.s), datetime.now()
        sch.pending.add("Global Reader")
        expired = [Role("Global Reader", "DirectoryRole", active=False)]
        self.assertEqual(sch.tick(expired, now, S.now(), True, True, False), [("reactivate",)])
        self.assertEqual(sch.tick(expired, now + timedelta(seconds=20), S.now(), True, True, False), [])      # too soon
        self.assertEqual(sch.tick(expired, now + timedelta(seconds=50), S.now(), True, True, False), [("reactivate",)])
        for _ in range(2):                                      # attempts 1 and 2 fail: still pending
            self.assertEqual(sch.attempt_finished(["Global Reader"], []), [])
            self.assertIn("Global Reader", sch.pending)
        self.assertEqual(sch.attempt_finished(["Global Reader"], []), [])                              # 3rd
        self.assertEqual(sch.attempt_finished(["Global Reader"], []), ["Global Reader"])               # 4th: given up
        self.assertNotIn("Global Reader", sch.pending)

    def test_reactivation_that_works_clears_the_role(self):
        sch = renew.Scheduler(self.s)
        sch.pending.add("A")
        self.assertEqual(sch.attempt_finished(["A"], ["A"]), [])
        self.assertEqual(sch.pending, set())

    def test_for_text(self):
        roles = [Role("A", "DirectoryRole"), Role("B", "DirectoryRole")]
        for r in roles:
            r.excluded = False
        text = renew.for_text(self.s, 4, roles, at("10:00"))
        self.assertTrue(text.startswith(" for 4 hours (until about 14:00)"), text)
        roles[1].excluded = True
        self.assertEqual(renew.for_text(self.s, 4, roles, at("10:00")), ".")            # different durations


if __name__ == "__main__":
    unittest.main()


class WorkHoursInputTest(unittest.TestCase):
    def test_valid_hours_are_normalised(self):
        self.assertEqual(S.validate_hours("7:30", " 16:30 "), ("07:30", "16:30"))

    def test_invalid_hours_are_refused(self):
        for start, end in (("abc", "16:30"), ("07:30", "7"), ("24:00", "23:00"), ("07:60", "16:00"), ("16:30", "07:30"), ("08:00", "08:00")):
            self.assertIsNone(S.validate_hours(start, end), (start, end))
