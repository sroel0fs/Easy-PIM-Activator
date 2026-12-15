# Changelog

All notable changes to the PIM Activator are documented here. This file is shown inside the app
(bottom right, "Changelog"). Format: Keep a Changelog, versioning: SemVer. The app version comes from `VERSION`.

## [1.8.6] - 2026-12-15

### Added
- The working hours of the automatic renewal (default 07:30 - 16:30) can be changed in the window: the "From" and "Until" fields under the switch. Wrong times are refused. They are saved with the other settings.

### Changed
- The ticket system is prefilled with `Ticketsystem` instead of a product name; change it in the window.
- There is no built-in app registration (client ID) or tenant any more. The first time you press Sign in the app asks for the Application (client) ID of your Entra app registration and remembers it in `registration.json` in the settings folder. `PIM_CLIENT_ID` overrides it.
- The tenant is no longer configured: the sign-in uses the `organizations` endpoint, so the tenant is the one of the account you sign in with (the app registration must be multi-tenant). `PIM_TENANT_ID` or `"tenantId"` in `registration.json` pins it to one tenant.
- The window shows a plain "PIM Activator" logo, and the product and package names no longer carry a company name (settings folder, package, app and installer names changed accordingly).

## [1.8.5] - 2026-11-05

### Added
- The automatic renewal switch turns itself on at 07:30 system time (or when the app is running after that and before 16:30), once per day. Switching it off by hand keeps it off for the rest of that day.
- "Mute notifications" switch below the automatic renewal switch: no tray balloons; messages still show in the window. Saved as `muteNotifications` in settings.json.

## [1.8.4] - 2026-11-03

### Changed
- Automatic renewal no longer extends roles 5 minutes before they end (Entra only allows that once the assignment has expired, so it failed or renewed only one role). Every role that is active while the switch is on is remembered; once they have expired all of them are activated again together. Nothing is done at the 5-minute mark any more.

## [1.8.3] - 2026-11-03

### Changed
- The "Activate all" confirmation is now a window in the app's own style (Signal Noir: themed background and title bar, themed Cancel / Activate all buttons, the roles listed in muted text) like the close prompt; it was a plain Windows message box.

## [1.8.2] - 2026-11-03

### Fixed
- Automatic renewal said "renewed" but the roles were not active afterwards: the app counted a request as done as soon as Entra accepted it (HTTP 201), but Entra can accept an extension request and still not carry it out (status Denied / Failed, waiting for approval, or the policy only allows extending in the last minutes). Now the answer's status is read, and after the renewal the roles are loaded again: a role only counts as renewed when its end time really moved later. Roles that were not extended are re-activated automatically as soon as they have expired (that is the moment a normal activation is possible), and the message says so ("N could not be extended ... re-activated automatically when they expire") instead of claiming success.
- A role that has just expired can still count as assigned for a minute, so the re-activation after expiry now tries up to 4 times, 45 seconds apart (it was one attempt). A failure is only reported after the last attempt; in between the Messages bar says it is trying again.

### Added
- Test hook `PIM_DEMO_EXTEND_SILENT=1` (demo mode): an extension is accepted but the end time does not move.

### Notes
- Not tried against a real tenant: which of the causes above applied to the roles in the report is not known (the renewal log lines did not contain the status). With this version the message and the fallback are correct whichever it is.

## [1.8.1] - 2026-11-03

### Changed
- Working hours are now 07:30 - 16:30 (were 08:00 - 16:00). The label next to the switch, its explanation and all messages follow the hours (they are built from `workStart` / `workEnd`).
- The duration rule of automatic renewal follows the new end time: the Duration box, but no more than the hours left until 16:30, counted up to the next whole hour: 12:30 - 13:29 at most 4 hours, 13:30 - 14:29 3 hours, 14:30 - 15:29 2 hours, 15:30 - 16:29 1 hour (the same rule as before shifted by half an hour: with an end at 16:00 it gave 14:00 - 14:59 2 hours and 15:00 - 15:59 1 hour). SecurityAdministrator still keeps its 2-hour maximum.
- The switch can only be turned on from 07:30 up to 16:29. Before 07:30 and from 16:30 pressing it is refused (message: "Automatic renewal only works during working hours (07:30 - 16:30) and switches itself off at 16:30. You can still activate roles by hand."), and it turns itself off at 16:30 as before. A switch saved as on is now also off when the app starts outside working hours (before it was switched off at the first check, a few seconds later, with a notice).
- Activating by hand is not tied to the working hours: Activate selected, Activate all and the SecurityAdministrator button work at any time (checked at 18:00). The notices that mention the switch-off now say so ("You can still activate roles by hand.").
- Saved settings: older versions wrote their default hours (08:00 - 16:00) into `settings.json`, which would have overruled the new defaults. Hours are now only read from a file that has `"workHoursVersion": 2` (written from this version on); an older file gets the new default hours. Hours you set yourself with this version are kept.

### Notes
- Checked in demo mode with a faked clock: durations at 12:00 (4 h), 13:40 (3 h), 14:40 (2 h), 15:20 (2 h), 15:40 (1 h), 16:10 (1 h); the switch at 07:29 (refused), 07:30 (on), 16:29 (on), 16:30 (refused); a saved-on switch at start at 16:30 (off) and 16:29 (on); old settings file read as 07:30 - 16:30; own hours with version 2 kept; manual activation at 18:00.

## [1.8.0] - 2026-11-03

### Changed
- Automatic renewal picks the right duration by itself: the Duration box, but no more than the whole hours left until the end of the working day (16:00). 14:00 - 14:59 gives 2 hours, 15:00 - 15:59 gives 1 hour; the same rule gives 3 hours at 13:00 - 13:59, and before 13:00 the Duration box applies (for example 4 hours). The excluded role (SecurityAdministrator) keeps its own maximum on top of that (2 hours or less). This only applies to automatic renewals; manual activation still uses the Duration box. The result message names the duration, for example "1 role renewed automatically for 2 hours (until about 15:29)."
- The auto-renew switch turns itself off at the end of the working day (16:00): the switch goes off, the setting is saved, and a notice (window and tray balloon) says so; if a role is about to expire at that moment the same notice says how soon. After that expiring roles only get the normal one-time reminder. The switch is for one day: the day it was switched on is stored (`autoRenewDay` in `settings.json`), and a switch left on from an earlier day is off when the app starts. Switching it on outside 08:00 - 16:00 is refused with a message and the switch stays off.

### Removed
- The warning in the last 30 minutes before 16:00 ("It is almost 16:00, so they are not renewed automatically") and the setting behind it (`noRenewMinutes`). Renewal now simply continues until 16:00, with the shorter durations above. The warning "Automatic renewal only runs between 08:00 and 16:00" for expiring roles is gone too: outside working hours the switch is off, so you get the normal reminder.

### Notes
- Checked in demo mode with a faked clock (`PIM_FAKE_NOW`): 10:00 gave 4 hours, 13:10 gave 3, 14:30 gave 2, 15:30 gave 1; at 16:05 the switch turned itself off with one combined notice; at 18:00 switching it on was refused (real mouse click); a switch left on "yesterday" was off at start; at 10:00 switching it on worked and was saved with today's date. A renewal at 15:59 still runs 1 hour, to about 16:59, as the rule asks.

## [1.7.3] - 2026-11-03

### Fixed
- The app did not come to the front after the splash screen: when another program had the foreground, the window opened behind it. The splash is a no-activate window and never takes the foreground, so by the time the real window opened Windows' foreground lock refused a plain `Activate()`. The window is now brought to the front explicitly (attaching to the foreground thread's input for the call, plus a z-order nudge and focus), when the app has finished loading and also when it is restored from the tray (click on the tray icon or on a balloon).
- Reproduced before the fix (foreground stayed with the other program in 3 of 3 starts) and checked after it: started with Claude or Outlook in front, the app took the foreground in 5 of 5 starts, including first launches of a new copy of the file (where the window appears about 2 s later), and after a tray restore.

## [1.7.2] - 2026-11-03

### Fixed
- The status card at the top ("Connected", account, role count) was cut off when the window got narrow. It sat in a column that could not shrink (minimum width 280 plus the full text), so at small widths it was pushed out of the window. It now takes the width that is left, and long text is shortened with an ellipsis; hovering the account or the role count shows the full text. Checked at 640 (the minimum), 700 and 900 px wide: the card stays inside the window with its right edge lined up with the cards below.
- The demo account name is longer now (adm.firstname.lastname@contoso.com) so the layout is tested with a realistic admin address.

## [1.7.1] - 2026-11-03

### Changed
- The "Activate SecurityAdministrator" button activates for 2 hours, the maximum its PIM group allows, whatever the Duration box says; the button shows it: "Activate SecurityAdministrator (2h)", and the tooltip explains it. The role gets the 2 hours everywhere, not only through the button: ticked together with other roles in "Activate selected" (one call per duration: the others get the Duration box, it gets 2 hours; the message reads for example "1 activated for 4 hours, 1 activated for 2 hours.") and when automatic renewal extends or re-activates it. The Duration box and its saved value are not changed by this.
- The number of hours is `excludedDurationHours` in `settings.json` (default 2, 1 to 24); it applies to every role matched by `excludeFromAll`.
- Checked in demo mode with the Duration box at 4 hours: the button gave 2 hours (1h 59m left), a mixed selection gave 4 hours and 2 hours.

## [1.7.0] - 2026-11-03

### Changed
- No automatic sign-in any more. The app starts signed out: the status card says "Not signed in" and the list area shows a "Sign in to see your PIM roles" text with a big Sign in button. The browser only opens when the button is pressed. After a failed or cancelled sign-in the button is back for a retry. While signed out the Select all / Clear / Refresh buttons are hidden.
- The list scrollbar only shows when the roles do not fit. An empty "no roles" text kept its margins and made the list slightly too tall, so the scrollbar always showed; that text is collapsed now when it has nothing to say.
- The auto-renew explanation wraps onto more lines when the window is narrow instead of being cut off (it is laid out in a grid column that gets the remaining width), and the Activate buttons wrap onto a second line when there is no room for all three. The list area no longer shows a keyboard focus outline.
- The message "Activate all skips: SecurityAdministrator* (change "excludeFromAll" ...)" is gone. In its place the role that "Activate all" skips has its own button, "Activate SecurityAdministrator", next to "Activate all": it activates just that role with the duration, justification and ticket shown, without a confirmation. When the role is already active the button reads "SecurityAdministrator is active" and is disabled; with several skipped roles it reads "Activate N excluded roles"; with none it is hidden. The tooltips of both buttons name the skipped roles. `excludeFromAll` in `settings.json` still decides which roles are skipped.

## [1.6.0] - 2026-11-03

### Added
- Automatic renewal: a switch "Re-activate automatically, 08:00 - 16:00" next to the Activate buttons (remembered). When on, a role that is within 5 minutes of expiring is renewed for the duration, justification and ticket shown in the window: first with an extend request (`selfExtend`), and a role that cannot be extended is activated again once it has expired (one attempt per role). The result is shown in the Messages bar and as a tray balloon.
- Renewal only runs between 08:00 and 16:00 and not in the last 30 minutes before 16:00. In that last half hour, or outside working hours, nothing is renewed and a warning is shown instead ("It is almost 16:00, so they are not renewed automatically." / "Automatic renewal only runs between 08:00 and 16:00."). `workStart`, `workEnd` ("HH:mm") and `noRenewMinutes` in `settings.json` change this.
- Test hooks for the demo: `PIM_FAKE_NOW`, `PIM_DEMO_SECONDS`, `PIM_DEMO_EXTEND_FAIL` (see CLAUDE.md).
- Checked in demo mode: extend works; extend fails and the role is re-activated after expiry; 15:45 warns; 18:00 warns. `selfExtend` itself was not tried against the real Graph API; if the role policy refuses an extension the app falls back to activating the role again after it expired.

### Changed
- The splash screen now appears instantly. It was a WPF window, and loading WPF is the slow part of starting, so it only showed when the app was nearly ready. It is now a lightweight window on its own thread, started as the first thing in the program, before WPF is loaded; the app loads in parallel behind it. Measured in the demo here: the splash is visible 65-140 ms after the program starts (the WPF version needed about 320 ms) and the app window follows about 0.25 s later. The very first launch of a new exe file is different: it took about 2 s before any window could show, because Windows scans a new, unsigned exe before the program starts running; no code inside the app can avoid that (code signing reduces it), and a second launch is back to about 0.1 s. Same look as before, in both themes.
- The program is marked DPI aware at the very start, the same mode WPF uses, so the splash is sharp on scaled displays.

### Fixed
- The time left of active roles was passed in whole minutes only, so a role with under a minute left counted as expired. Seconds are passed now.

## [1.5.0] - 2026-11-03

### Added
- Splash screen: a small Signal Noir card (logo, "PIM Activator", a status line, an animated bar, version) appears the moment the exe starts, before the main window is built, and fades out when the window is ready. The bar animation runs on the render thread, so it keeps moving while the window is being built. It follows the saved theme (dark or light).
- Loading screen in the role list: while signing in the list area shows an animated bar with "Signing in" and what to do ("Complete the sign-in in the browser window that opened. This window continues by itself."); while the roles are fetched it shows "Loading your PIM roles". Before this the list was empty during the wait.
- When signed out, the empty list now says "Not signed in. Press "Sign in" to connect."

### Notes
- On a warm start the splash is on screen only briefly (about 0.1 s in the demo here); it is meant for slower starts, such as the first start after a download or with antivirus scanning the exe.
- Test hook: the environment variable `PIM_SPLASH_HOLD_MS` keeps the splash up that many milliseconds longer.

## [1.4.0] - 2026-11-03

### Added
- System tray: minimizing the window hides it to the system tray (no taskbar button). Click the tray icon to open it again; right-click gives "Open PIM Activator" and "Exit". The tray tooltip shows how many roles are active.
- Closing the window (X) asks: "Keep in system tray", "Close app" or "Cancel". The question is a themed dialog. "Exit" in the tray menu and a Windows logoff/shutdown close the app without asking.
- Expiry reminder: once, when the first active role is within 5 minutes of expiring, the app shows "Your PIM roles expire in 5 minutes." as a notice in the window and as a balloon at the tray (also when the window is minimized or behind other windows). Clicking the balloon opens the app. It is one general reminder, not one per role; it re-arms when no active role is within 5 minutes any more.
- `--demo-soon` starts the demo with one role about to expire, to see the reminder.

### Changed
- The countdown and the reminder check now run every 15 seconds (was 30).
- Checked in demo mode: minimize and restore through the tray icon, the close prompt with all three answers, the reminder text. The balloon itself was not observed on screen.

## [1.3.3] - 2026-11-03

### Fixed
- The loading bar on top of the Messages card did not follow the card's rounded corners. The card's content is now clipped to the card's inner curve, so the bar is cut along the corners.

## [1.3.2] - 2026-11-03

### Fixed
- The red/pink accent line on top of the activation card did not follow the card's rounded corners and stuck out past the edges. It is now a top border drawn on the card's own rounded outline, so it follows the curve and tapers off flush with the edge.

## [1.3.1] - 2026-11-03

### Changed
- App icon (taskbar, title bar, exe, shortcuts) is now a white "P" on the red signal-gradient tile at every size, instead of "PIM" on a dark tile (which was cramped at taskbar size).

## [1.3.0] - 2026-11-03

### Added
- The browser window used for sign-in closes by itself once sign-in is done. The sign-in opens in its own Edge or Chrome app window (the default browser, if it is one of these); after "Signed in" has been shown for a moment, exactly that window is closed (recognised by its page title), never the user's other windows or tabs. With another default browser a normal tab opens as before (the page tries to close it, browsers usually refuse). `closeBrowserAfterSignIn` in `settings.json` (default `true`) switches this off.
- Checked: the window lookup and close against a local test page in Edge. Not yet seen with a real Microsoft sign-in.

## [1.2.1] - 2026-11-03

### Changed
- Ticket number is prefilled with `12345` and ticket system with `Ticketsystem`; both can be changed in the window. The prefilled number is `defaultTicketNumber` in `settings.json`. A ticket number typed in the window is not remembered. An empty ticket system saved by an earlier version falls back to `Ticketsystem`.

## [1.2.0] - 2026-11-03

### Changed
- New look, still Signal Noir: logo with a Dark/Light switch and a status card (dot, account, role count) at the top; roles as chips in "Directory roles" and "Groups" (amber dot = eligible, green dot with time left = active, red outline and check = ticked); the activation fields in one row; a collapsible Messages bar with a session log; Manual and Changelog as red links and the version in the footer.
- Errors and partly failed activations show in a coloured notice above the role list (red or amber).
- The window title bar and its border now use the app colour (Windows 11), in both themes.

### Fixed
- Filter box: the hint text and the caret overlapped. The text box applied its padding twice; the hint is now part of the text box template and starts exactly where the typed text starts.

### Added
- New app icon: "PIM" on a near-black tile with a signal-gradient rim (generated by `build.ps1`, used for the exe and the window).

## [1.1.1] - 2026-11-03

### Fixed
- After a successful browser sign-in the app showed "An error occurred while sending the request." The exe now enables TLS 1.2 explicitly and uses the Windows proxy with the signed-in user's credentials for its calls to Microsoft.
- The exe now declares .NET Framework 4.8 as its target, so it no longer runs with the legacy .NET 4.0 network defaults (old TLS). This is the likely cause of the error above.
- Errors now show the underlying cause (inner exceptions) instead of the generic message.

## [1.1.0] - 2026-11-03

### Changed
- No PowerShell 7 and no Graph modules needed any more. The exe signs in and calls Microsoft Graph itself: same app registration, scopes and Graph calls as `Invoke-PimActivator.ps1` 3.2.0 (directory roles and PIM groups, `selfActivate` requests, ticket info, the same friendly failure reasons). Sign-in is the browser flow (authorization code with PKCE, redirect to `http://localhost`), refreshed in the background.
- The first start is quick: no module installation.

### Fixed
- The Manual and Changelog windows were black (they could not see the theme colours of the main window).

### Removed
- `PimWorker.ps1` and the embedded PowerShell scripts.

### Notes
- Not yet tested with a real sign-in or activation. Checked: the build, demo mode, the local sign-in listener, and that Entra accepts the app registration with a localhost redirect.

## [1.0.0] - 2026-11-03

First release: a Windows desktop app (single `PimActivator.exe`) around the two existing PowerShell scripts.

### Added
- Window in the "Signal Noir" theme (signal red glow on near-black, light and dark variant, the switch is in the header and is remembered) with the logo.
- Signs in to Microsoft Graph with the browser flow of `Invoke-PimActivator.ps1` and lists all eligible PIM roles (directory roles and PIM groups) with their state: Eligible, or Active with the time left.
- Activate selected roles (tick the ones you want) or Activate all (every eligible role that is not active yet, after a confirmation).
- Duration (1, 2, 4 or 8 hours), justification, optional ticket number and ticket system; justification, duration and ticket system are remembered.
- "Activate all" skips the SecurityAdministrator role (pattern `SecurityAdministrator*`), like `Activate-PIM.ps1` did. The list is `excludeFromAll` in `settings.json`; a skipped role can still be ticked by hand.
- Per-role result after activation, with the friendly reason from the engine (approval needed, MFA, ticket required, duration too long).
- Search box, refresh, live countdown of active roles.
- Manual and Changelog inside the app. `--demo` starts the app with fake data and no sign-in.
- The engine scripts are embedded in the exe and written to `%LOCALAPPDATA%\PimActivator\engine`. `Invoke-PimActivator.ps1` is used unchanged (library version 3.2.0); `PimWorker.ps1` is the new bridge between the exe and the library.

### Notes
- Needs PowerShell 7 (`pwsh.exe`), same as the original scripts. The exe tells you if it is missing.
- Not yet tested against a real tenant: the sign-in, role listing and activation paths were only exercised in demo mode.
