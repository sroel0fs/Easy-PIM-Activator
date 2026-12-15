PIM ACTIVATOR - USER MANUAL
Manual version 1.8.6 (belongs to app version 1.8.6)

WHAT IT IS
A small Windows app to switch on your Microsoft Entra PIM rights: all at once, or only the ones you pick. It talks to Microsoft Graph itself: PowerShell is not needed.

BEFORE YOU START
- Windows 10 or 11 with .NET Framework 4.8 (built in). Nothing else to install: no PowerShell 7 and no Graph modules.
- You activate rights on the account you sign in with. Use your admin account.

STARTING
1. Start PimActivator.exe. A small splash screen with the logo and a moving bar shows while the app loads, then the window opens. The app does not sign in by itself: the status card says "Not signed in" and the list area shows a big "Sign in" button.
2. Press "Sign in". The status card shows "Signing in" (amber dot) and the list area a moving bar, until you have signed in; then "Loading your PIM roles" while your roles are fetched. A small browser window opens (Edge or Chrome, whichever is your default). Sign in with your admin account and approve the permissions if asked. When the sign-in is done the window shows "Signed in" for a moment and closes by itself; it never closes your other browser windows or tabs. With another default browser (for example Firefox) a normal tab opens instead and you close it yourself. To always use a normal tab, set closeBrowserAfterSignIn to false in settings.json.
   The first time you press "Sign in" the app asks for the Application (client) ID of your Entra app registration and remembers it (in registration.json in the settings folder; the environment variable PIM_CLIENT_ID overrides it). There is no built-in app registration, and you do not enter a tenant: the tenant is the one of the account you sign in with, so the app registration must be a multi-tenant public client with the redirect URI http://localhost and admin consent for the scopes. A tenant ID or domain in PIM_TENANT_ID or registration.json ("tenantId") pins the sign-in to one tenant.
3. The dot turns green ("Connected"), your account and the number of roles are shown in the status card and your roles are listed.

THE ROLE LIST
- Roles are shown as chips in two groups: "Directory roles" (Entra directory roles) and "Groups" (PIM-for-groups memberships, Member or Owner).
- Click a chip to tick it: it gets a red outline and a check mark. Click again to untick.
- The dot shows the state: amber = eligible, you can activate it. Green = already active, with the time left (for example 2h 21m). Active chips cannot be ticked.
- Use the filter box to find a role. "Refresh" reloads the list (also useful to see the new state after a few minutes). "Select all" ticks every eligible role that "Activate all" would also activate. "Clear" removes all ticks. "Refresh" reloads the list (also useful to see the new state after a few minutes). "Select all" ticks every eligible role that "Activate all" would also activate. "Clear" removes all ticks.

ACTIVATING
Fill in the panel on the right:
- Duration: 1, 2, 4 or 8 hours. If the policy of a role allows less, that role fails and says so.
- Justification: required. Default "Admin work". It is remembered.
- Ticket number and ticket system: prefilled with 12345 and Ticketsystem; change them in the window when needed (empty ticket number = no ticket is sent). Some roles require a ticket by policy.

Then either:
- Tick the roles you want and press "Activate selected (n)", or
- Press "Activate all (n)" for every eligible role that is not active yet. You get a list to confirm first.

When it is done the Messages bar shows how many roles were activated. If some failed, a coloured notice above the role list shows the reason per role (amber = some failed, red = all failed). Click "Messages" to open the log of this session. The reasons:
- "Requires approval from a PIM admin" - the role needs approval; it is not active yet.
- "MFA required" - finish the MFA prompt and try again.
- "Ticket number required by policy" - fill in the ticket number.
- "Requested duration exceeds policy maximum" - choose a shorter duration.
- "Already assigned" - the role is still switching off or on; try again in a few minutes.

WHAT "ACTIVATE ALL" SKIPS, AND THE EXTRA BUTTON
By default roles named SecurityAdministrator* (the PIM group) are not part of "Activate all" (this matches the old Activate-PIM.ps1). They have their own button, "Activate SecurityAdministrator", next to "Activate all": it activates just that role for 2 hours (the maximum of that PIM group, shown on the button as "(2h)") with the justification and ticket shown above, without a confirmation. The Duration box does not apply to it. The same goes when you tick the role and use "Activate selected" together with other roles (they get the Duration box, it gets 2 hours), and when automatic renewal renews it. Change the 2 hours with excludedDurationHours in settings.json. Once the role is active the button says "SecurityAdministrator is active" and is greyed out. You can also tick the role yourself and use "Activate selected". Hover over the buttons to see which roles are skipped.
To change which roles are skipped (and get the extra button) edit "excludeFromAll" in settings.json (see below). Wildcards * and ? work. If several roles match, the button says "Activate N excluded roles". With no entries nothing is skipped and the extra button is not shown.

SYSTEM TRAY AND CLOSING
- Minimize: the window hides to the system tray (the taskbar button disappears). The app keeps running, so your roles stay on screen and the reminder below keeps working. Click the tray icon to open the window again. Windows may put the icon under the "^" (hidden icons) arrow; drag it onto the taskbar to keep it visible.
- Right-click the tray icon: "Open PIM Activator" or "Exit". The tooltip shows how many roles are active.
- Close (the X): a question appears. "Keep in system tray" hides the window, "Close app" quits, "Cancel" does nothing. "Exit" in the tray menu quits without asking.
- Roles that are active stay active when you quit: closing the app does not switch anything off.

EXPIRY REMINDER
When the first of your active roles has 5 minutes left, the app tells you once: "Your PIM roles expire in 5 minutes." It shows as a notice in the window and as a balloon at the tray, also when the window is minimized or behind other windows (click the balloon to open the app). It is one general reminder, not one per role. Activate the roles again if you still need them. The next reminder comes when a later activation reaches its last 5 minutes. The app has to be running (in the tray is fine); if it is closed there is no reminder.

MUTE NOTIFICATIONS
The "Mute notifications" switch (below the automatic renewal switch) turns off the balloons at the tray: the expiry reminder, renewal results and the "Still running in the system tray" hint. Everything is still shown in the Messages bar in the window, so nothing is lost. The choice is remembered.

AUTOMATIC RENEWAL
Switch on "Re-activate automatically, 07:30 - 16:30" (next to the Activate buttons) and the app keeps your roles on while you work:
- The switch turns itself on at 07:30 (system time), or as soon as the app is running after that and before 16:30, once per day. You do not have to switch it on yourself. If you switch it off by hand it stays off for the rest of that day (also after a restart) and is on again the next day.
- The app does not extend roles early. Every role that is active while the switch is on is remembered; when it has expired the app activates it again, with the justification and ticket currently shown in the window. All remembered roles that have expired are activated in one go (it waits while one of them has less than a minute left). If Entra still counts a role as assigned for a moment after it expired, the app tries again, up to 4 attempts 45 seconds apart. The message says which roles were activated and which were not; it never reports an activation that did not happen. The result shows in the Messages bar and as a balloon at the tray. Expect the roles to be off for a short moment (usually under a minute) at each expiry.
- The duration is picked for you so the roles end around the end of the working day: the Duration box, but no more than the hours left until 16:30, counted up to the next whole hour. So before 12:30 it is the Duration box (for example 4 hours), 12:30 - 13:29 gives at most 4 hours, 13:30 - 14:29 gives 3 hours, 14:30 - 15:29 gives 2 hours and 15:30 - 16:29 gives 1 hour. SecurityAdministrator keeps its own maximum of 2 hours (also less later in the day).
- The switch is for one working day. At 16:30 it turns itself off and tells you so (together with the expiry warning if a role is about to expire); roles that expire after that are not renewed, you get the normal one-time reminder instead. The next day it switches itself on again at 07:30. You can only switch it on between 07:30 and 16:30; before 07:30 and from 16:30 a message says so and the switch stays off, and a switch that was left on is off when the app starts at those times or on another day.
- Activating by hand is never tied to these hours: "Activate selected", "Activate all" and the SecurityAdministrator button work at any time of day. Only the automatic renewal stops at 16:30.
- It re-activates every role that was active while the switch was on, also roles you switched on elsewhere, for example in the Azure portal.
- The app has to be running (in the tray is fine). If it is closed nothing is renewed.
- Roles that need approval or an MFA step cannot be renewed automatically; the message names them. Then use Activate by hand.
- Change the working hours in the window: the "From" and "Until" fields under the switch ("HH:mm", default 07:30 and 16:30; the end must be after the start, wrong times are refused). They are saved in settings.json as workStart and workEnd; keep "workHoursVersion": 2 next to them: a settings file without it (written by an older version, which saved 08:00 - 16:00) is read with the new default hours. The day the switch was turned on is kept in autoRenewDay (do not edit).
- Without the switch you only get the one-time reminder described above.

THEME
The Dark / Light switch next to the logo changes the theme; the choice is remembered. Logo, colours and the window title bar follow the Signal Noir theme (the title bar colour needs Windows 11; on Windows 10 it stays the system colour).
The Manual and Changelog links are at the bottom left.

FILES AND SETTINGS
Everything is under %LOCALAPPDATA%\PimActivator\
- settings.json - theme, duration, justification, ticketSystem, defaultTicketNumber (the prefilled number), closeBrowserAfterSignIn (true/false), autoRenew (true/false), excludedDurationHours (hours for the role "Activate all" skips, default 2), workStart, workEnd, autoRenewDay and autoRenewOffDay (managed by the app), muteNotifications (true/false, the same as the "Mute notifications" switch), excludeFromAll. Edit it while the app is closed.
A ticket number you type in the window is not remembered: the next start shows defaultTicketNumber again. Your PIM roles are not stored.

DEMO MODE
Start the exe with --demo (for example: PimActivator.exe --demo) to try the window with fake roles and no sign-in. Nothing is activated. With --demo-soon one role is about to expire, so you can see the expiry reminder after a few seconds.

TROUBLESHOOTING
- Sign-in fails or the browser does not open: press "Sign in" again. Close other Microsoft sign-in tabs first.
- "Sign-in timed out": the browser sign-in must be completed within 5 minutes. Press "Sign in" to try again.
- "Sign-in failed" with an AADSTS code: pass the code to IT. It comes from Microsoft Entra (for example consent or conditional access).
- A role does not show up: press "Refresh". Roles you are only eligible for through a group that you cannot read are skipped by Graph.
- Windows SmartScreen or AppLocker blocks the exe: the exe is not code-signed. Ask IT to allow it or sign it.
- Nothing shows for a couple of seconds after starting the exe for the first time (only the busy cursor): Windows scans a new or downloaded exe, and the program itself has not started yet, so it cannot show anything. This happens once per new copy of the exe (each new version); the next start is quick and shows the splash screen within a fraction of a second. Signing the exe (ask IT) shortens the first start, and so does keeping the exe in a folder that antivirus trusts.

VERSION HISTORY OF THIS MANUAL
1.0.0 - first version.
1.1.0 - no PowerShell 7 needed any more; manual window fixed.
1.2.0 - new look (role chips, status card, Messages bar, title bar in the theme colour), filter box fixed, new app icon.
1.2.1 - ticket number (12345) and ticket system (Ticketsystem) are prefilled.
1.3.0 - the sign-in window closes by itself after sign-in.
1.3.1 - app icon is a white P on the red tile.
1.3.2 - accent line on the activation card follows the rounded corners.
1.3.3 - loading bar above Messages follows the rounded corners.
1.4.0 - minimize to the system tray, close prompt (tray or exit), one-time reminder 5 minutes before roles expire.
1.5.0 - splash screen at start, loading screen in the role list while signing in and loading roles.
1.6.0 - splash screen appears instantly (before the app loads); automatic renewal between 08:00 and 16:00 with a warning near 16:00.
1.7.0 - Sign in button instead of automatic sign-in; scrollbar only when needed; auto-renew text wraps; own button for the role "Activate all" skips.
1.7.1 - the SecurityAdministrator button (and that role anywhere else) activates for 2 hours, the maximum of its PIM group.
1.7.2 - the status card at the top no longer gets cut off in a narrow window; long text is shortened (hover for the full text).
1.7.3 - the window comes to the front after the splash screen and when restored from the tray.
1.8.0 - automatic renewal picks the duration by time of day (ends around 16:00), switches itself off at the end of the day; the "almost 16:00" warning is gone.
1.8.1 - working hours are 07:30 - 16:30; the duration rule follows the new end time; the switch cannot be turned on outside the working hours; manual activation is never limited.
1.8.2 - automatic renewal checks that the roles were really extended and re-activates the ones that were not, after they expire (up to 4 attempts).
1.8.3 - the "Activate all" confirmation is in the app's own style.
1.8.4 - automatic renewal no longer extends roles 5 minutes before the end; it waits until the roles have expired and then activates all of them again.
1.8.5 - the automatic renewal switch turns itself on at 07:30; new "Mute notifications" switch.
1.8.6 - no built-in app registration or tenant any more: the app asks for the client ID once and the tenant comes from the account you sign in with; the working hours of the automatic renewal are set in the window (From / Until).
