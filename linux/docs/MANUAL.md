# PIM Activator - Linux edition

Manual version 1.0.9 (belongs to app version 1.0.9)

## What it is

A small desktop app to switch on your Microsoft Entra PIM rights: all at once, or only the ones you pick. It is the Linux edition of the PIM Activator (the Windows edition has the same features), made for CachyOS and other Arch-based systems with KDE Plasma, and it also runs on other Linux desktops. It talks to Microsoft Graph itself; PowerShell is not needed.

## Installing

This is the short version; the full installation and deployment guide (checking the download, rolling out to several machines, proxy and certificate notes, settings for a team) is `docs/INSTALL.md`, also in the root of the deployment package.

You need Python 3 and PySide6 (Qt for Python). On CachyOS / Arch:

```
sudo pacman -S python pyside6
```

Then pick one way to install the app:

1. **As a package** (recommended; it is removed cleanly with `pacman -R pim-activator`). In the `packaging` folder:
   `makepkg -si`
2. **For your user only**, no root needed. In the `packaging` folder: `sh install.sh`. It installs under `~/.local` and adds the app to the application menu (Utilities > PIM Activator). Remove it with `sh uninstall.sh` (add `--purge` to remove your settings too).
3. **Without installing**: in the `linux` folder run `sh run.sh`.

Try the window first, without signing in, with `pim-activator --demo` (or `sh run.sh --demo`).

## Starting

1. Start PIM Activator. A splash screen with the logo and a moving bar shows while the app loads, then the window opens. The app does not sign in by itself: the status card says "Not signed in" and the list area shows a big "Sign in" button.
2. Press "Sign in". Your default browser opens (through `xdg-open`). Sign in with your admin account and approve the permissions if asked. When the sign-in is done the page says "Signed in"; you can close that tab. If no browser opens, the link is in the Messages log (click "Messages" at the bottom): open it by hand.
   The first time you press "Sign in" the app asks for the Application (client) ID of your Entra app registration and remembers it (in registration.json in the settings folder; the environment variable PIM_CLIENT_ID overrides it). There is no built-in app registration, and you do not enter a tenant: the tenant is the one of the account you sign in with, so the app registration must be a multi-tenant public client with the redirect URI http://localhost and admin consent for the scopes. A tenant ID or domain in PIM_TENANT_ID or registration.json ("tenantId") pins the sign-in to one tenant.
3. The dot turns green ("Connected"), your account and the number of roles are shown in the status card and your roles are listed.

## The role list

- Roles are shown as chips in two groups: "Directory roles" (Entra directory roles) and "Groups" (PIM-for-groups memberships, Member or Owner).
- Click a chip to tick it: it gets a red outline and a check mark. Click again to untick.
- The dot shows the state: amber = eligible, you can activate it. Green = already active, with the time left (for example 2h 21m). Active chips cannot be ticked.
- Use the filter box to find a role. "Refresh" reloads the list. "Select all" ticks every eligible role that "Activate all" would also activate. "Clear" removes all ticks.

## Activating

Fill in the panel at the bottom:

- Duration: 1, 2, 4 or 8 hours. If the policy of a role allows less, that role fails and says so.
- Justification: required. Default "Admin work". It is remembered.
- Ticket number and ticket system: prefilled with 12345 and Ticketsystem; change them in the window when needed (an empty ticket number means no ticket is sent). Some roles require a ticket by policy.

Then either tick the roles you want and press "Activate selected (n)", or press "Activate all (n)" for every eligible role that is not active yet (you get a list to confirm first).

When it is done the Messages bar shows how many roles were activated. If some failed, a coloured notice above the role list shows the reason per role (amber = some failed, red = all failed). The reasons:

- "Requires approval from a PIM admin" - the role needs approval; it is not active yet.
- "MFA required" - finish the MFA prompt and try again.
- "Ticket number required by policy" - fill in the ticket number.
- "Requested duration exceeds policy maximum" - choose a shorter duration.
- "Already assigned" - the role is still switching off or on; try again in a few minutes.

## What "Activate all" skips, and the extra button

By default roles named SecurityAdministrator* (the PIM group) are not part of "Activate all". They have their own button, "Activate SecurityAdministrator (2h)", next to "Activate all": it activates just that role for 2 hours (the maximum of that PIM group) with the justification and ticket shown above, without a confirmation. The Duration box does not apply to it. The same goes when you tick the role and use "Activate selected" together with other roles (they get the Duration box, it gets 2 hours), and when automatic renewal renews it. Change the 2 hours with `excludedDurationHours` in settings.json. Once the role is active the button says "SecurityAdministrator is active" and is greyed out.

To change which roles are skipped (and get the extra button) edit `excludeFromAll` in settings.json. Wildcards `*` and `?` work. With no entries nothing is skipped and the extra button is not shown.

## System tray and closing

- Minimize: the window hides to the system tray and the app keeps running, so your roles stay on screen and the reminders keep working. Click the tray icon to open the window again; right-click gives "Open PIM Activator" and "Exit".
- Close (the X): a question appears. "Keep in system tray" hides the window, "Close app" quits, "Cancel" does nothing. "Exit" in the tray menu quits without asking.
- Roles that are active stay active when you quit: closing the app does not switch anything off.
- The tray icon is always shown while the app runs. Shells such as Caelestia (Quickshell) or Waybar need their tray module switched on; the icon appears there as soon as it exists.
- Wayland compositors that draw no title bar (Hyprland, Caelestia): the window has its own minimize, maximize and close buttons at the top right (automatic outside KDE Plasma; `windowButtons` in settings.json: `auto`, `on` or `off`).
- KDE Plasma has a system tray. GNOME has none by default: install the "AppIndicator and KStatusNotifierItem Support" extension. Without a tray the window minimizes normally, closing the X quits the app, and reminders are shown as desktop notifications (`notify-send`, package `libnotify`) when it is available.

## Expiry reminder

When the first of your active roles has 5 minutes left, the app tells you once: "Your PIM roles expire in 5 minutes." It shows as a notice in the window and as a notification at the tray. It is one general reminder, not one per role. Activate the roles again if you still need them. The next reminder comes when a later activation reaches its last 5 minutes. The app has to be running (in the tray is fine).

## Mute notifications

The "Mute notifications" switch (below the automatic renewal switch) turns off the desktop pop-ups: the expiry reminder, renewal results and the "Still running in the system tray" hint. Everything is still shown in the Messages bar in the window, so nothing is lost. The choice is remembered.

## Automatic renewal

Switch on "Re-activate automatically, 07:30 - 16:30" (next to the Activate buttons) and the app keeps your roles on while you work:

- The switch turns itself on at 07:30 (system time), or as soon as the app is running after that and before 16:30, once per day. You do not have to switch it on yourself. If you switch it off by hand it stays off for the rest of that day (also after a restart) and is on again the next day.
- The app does not extend roles early. Every role that is active while the switch is on is remembered; when it has expired the app activates it again, with the justification and ticket currently shown in the window. All remembered roles that have expired are activated in one go (it waits while one of them has less than a minute left). If Entra still counts a role as assigned for a moment after it expired, the app tries again, up to 4 attempts 45 seconds apart. The message says which roles were activated and which were not; it never reports an activation that did not happen. Expect the roles to be off for a short moment (usually under a minute) at each expiry.
- The duration is picked for you so the roles end around the end of the working day: the Duration box, but no more than the hours left until 16:30, counted up to the next whole hour. So before 12:30 it is the Duration box (for example 4 hours), 12:30 - 13:29 gives at most 4 hours, 13:30 - 14:29 gives 3 hours, 14:30 - 15:29 gives 2 hours and 15:30 - 16:29 gives 1 hour. SecurityAdministrator keeps its own maximum of 2 hours (also less later in the day).
- The switch is for one working day. At 16:30 it turns itself off and tells you so (together with the expiry warning if a role is about to expire); roles that expire after that are not renewed, you get the normal one-time reminder instead. The next day it switches itself on again at 07:30. You can only switch it on between 07:30 and 16:30; before 07:30 and from 16:30 a message says so and the switch stays off, and a switch that was left on is off when the app starts at those times or on another day.
- Activating by hand is never tied to these hours: "Activate selected", "Activate all" and the SecurityAdministrator button work at any time of day. Only the automatic renewal stops at 16:30.
- It re-activates every role that was active while the switch was on, also roles you switched on elsewhere, for example in the Azure portal.
- The app has to be running (in the tray is fine). If it is closed nothing is renewed.
- Roles that need approval or an MFA step cannot be renewed automatically; the message names them. Then use Activate by hand.
- Change the working hours in the window: the "From" and "Until" fields under the switch ("HH:MM", default 07:30 and 16:30; the end must be after the start, wrong times are refused). They are saved in settings.json as `workStart` and `workEnd`. The day the switch was turned on is kept in `autoRenewDay` (do not edit).

## Theme

The Dark / Light switch next to the logo changes the theme (Signal Noir); the choice is remembered. The window frame and title bar are drawn by your desktop and keep your system theme.

## Files and settings

Everything is under `~/.config/pim-activator/` (or `$XDG_CONFIG_HOME/pim-activator/`).

- `settings.json` - theme, durationHours, justification, ticketSystem, defaultTicketNumber (the prefilled number), autoRenew, excludedDurationHours, workStart, workEnd, workHoursVersion, autoRenewDay and autoRenewOffDay (managed by the app), muteNotifications (true/false, the same as the "Mute notifications" switch), excludeFromAll, windowButtons ("auto", "on", "off"; Linux only). The keys are the same as in the Windows edition. Edit it while the app is closed.

A ticket number you type in the window is not remembered: the next start shows defaultTicketNumber again. Your PIM roles and your sign-in are not stored: you sign in again at every start.

## Demo mode

`pim-activator --demo` tries the window with fake roles and no sign-in. Nothing is activated. With `--demo-soon` one role is about to expire, so you can see the expiry reminder after a few seconds.

## Troubleshooting

- "PySide6 is missing": `sudo pacman -S pyside6`.
- Sign-in fails or the browser does not open: press "Sign in" again, or open the link from the Messages log. Close other Microsoft sign-in tabs first. A browser must be set as default (`xdg-settings get default-web-browser`).
- "Sign-in timed out": the browser sign-in must be completed within 5 minutes. Press "Sign in" to try again.
- "Sign-in failed" with an AADSTS code: pass the code to IT. It comes from Microsoft Entra (for example consent or conditional access).
- The window does not come to the front on its own (Wayland): the compositor decides which window may take focus. Click the app in the panel or the tray icon.
- A role does not show up: press "Refresh".
- There is no tray icon (GNOME): see "System tray and closing".

## Differences from the Windows edition

- The sign-in browser window is not closed by the app (a normal tab is used; the "Signed in" page tries to close it, browsers usually refuse).
- The title bar colour is not themed (the desktop draws it).
- No PowerShell, no .NET: Python and Qt.

## Checking a new build

Two automatic checks, both in the `linux` folder:

- `python3 -m unittest discover -s tests -t .` - the logic (sign-in, Graph calls, renewal rules, packaging files) against a fake Microsoft server. No window is opened.
- `python3 tools/qt_check.py` - starts the real window with the real Qt on the "offscreen" platform (no screen needed), clicks its buttons, waits for the background work, checks the results and saves screenshots in `docs/screenshots`. It uses the demo mode.

To repeat both inside an Arch Linux in WSL on Windows: `tools/wsl-test-setup.sh` (installs Python and PySide6), `tools/wsl-run-tests.sh` (runs both checks) and `tools/wsl-package-test.sh` (builds the PKGBUILD, installs the package, starts it and removes it).

What these cannot show is a real desktop: after installing, look by hand with `pim-activator --demo` at the tray icon (minimize, click the icon, the close question), the notifications, whether the window comes to the front (Wayland), the title bar, and then do a real sign-in with your browser.

## Version history of this manual

1.0.0 - first version of the Linux edition (same features as the Windows edition 1.8.1).
1.0.1 - checked with the real Qt on Arch Linux; fixes; the automatic checks are described; the menu entry is under Utilities.
1.0.2 - deployment package and installation guide (docs/INSTALL.md); the "Installing" section points to them.
1.0.3 - the tray icon is always shown and looked for again after start; own window buttons on Wayland without a title bar.
1.0.4 - automatic renewal checks that the roles were really extended and re-activates the ones that were not, after they expire.
1.0.5 - the "Activate all" confirmation is in the app's own style.
1.0.6 - automatic renewal no longer extends roles 5 minutes before the end; it waits until the roles have expired and then activates all of them again.
1.0.7 - the code is shared with the new macOS edition; nothing changes for Linux users.
1.0.8 - the automatic renewal switch turns itself on at 07:30; new "Mute notifications" switch.
1.0.9 - no built-in app registration or tenant any more: the app asks for the client ID once and the tenant comes from the account you sign in with; the working hours of the automatic renewal are set in the window (From / Until) (Windows 1.8.6).
