# PIM Activator - macOS edition

Manual version 1.0.2 (belongs to app version 1.0.2)

## What it is

A small desktop app to switch on your Microsoft Entra PIM rights: all at once, or only the ones you pick. It is the macOS edition of the PIM Activator (the Windows and Linux editions have the same features). It talks to Microsoft Graph itself; PowerShell is not needed.

## Installing

The full guide (checking the download, rolling out to several Macs, signing) is `docs/INSTALL.md`, also next to the download. Short version:

1. Open the `.dmg` and drag "PIM Activator" to Applications.
2. The first time: right-click the app, choose Open, and confirm (the app is not notarized by Apple, so macOS asks once). If macOS says the app is damaged, run `xattr -dr com.apple.quarantine "/Applications/PIM Activator.app"` in Terminal.
3. Try the window first, without signing in: `"/Applications/PIM Activator.app/Contents/MacOS/PIM Activator" --demo`.

## Starting

1. Start PIM Activator. A splash screen shows while the app loads, then the window opens. The app does not sign in by itself: the status card says "Not signed in" and the list area shows a big "Sign in" button.
2. Press "Sign in". Your default browser opens. Sign in with your admin account and approve the permissions if asked. When it is done the page says "Signed in"; you can close that tab. If no browser opens, the link is in the Messages log (click "Messages" at the bottom): open it by hand.
   The first time you press "Sign in" the app asks for the Application (client) ID of your Entra app registration and remembers it (in registration.json in the settings folder; the environment variable PIM_CLIENT_ID overrides it). There is no built-in app registration, and you do not enter a tenant: the tenant is the one of the account you sign in with, so the app registration must be a multi-tenant public client with the redirect URI http://localhost and admin consent for the scopes. A tenant ID or domain in PIM_TENANT_ID or registration.json ("tenantId") pins the sign-in to one tenant.
3. The dot turns green ("Connected"), your account and the number of roles are shown and your roles are listed.

## The role list

- Roles are shown as chips in two groups: "Directory roles" and "Groups" (PIM-for-groups memberships, Member or Owner).
- Click a chip to tick it: it gets a red outline and a check mark. Click again to untick.
- The dot shows the state: amber = eligible, green = already active, with the time left. Active chips cannot be ticked.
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

By default roles named SecurityAdministrator* (the PIM group) are not part of "Activate all". They have their own button, "Activate SecurityAdministrator (2h)": it activates just that role for 2 hours (the maximum of that PIM group) with the justification and ticket shown above, without a confirmation. The same goes when you tick the role and use "Activate selected" together with other roles, and when automatic renewal activates it again. Change the 2 hours with `excludedDurationHours` in settings.json. Which roles are skipped is `excludeFromAll` in settings.json (wildcards `*` and `?`; with no entries nothing is skipped).

## Menu bar and closing

- The app has an icon in the menu bar (top right) while it runs. Click it to open the window; its menu has "Open PIM Activator" and "Exit".
- Minimize: the window goes to the menu bar and the app keeps running, so the reminders and the automatic renewal keep working. Click the menu-bar icon or the Dock icon to open the window again.
- Close (the red button): a question appears. "Keep in menu bar" hides the window, "Close app" quits, "Cancel" does nothing. Cmd+Q asks the same question; "Exit" in the menu-bar menu quits without asking.
- Roles that are active stay active when you quit: closing the app does not switch anything off.
- Notifications ("Your PIM roles expire in 5 minutes", renewal results) appear in the macOS notification centre. If you do not see them, allow notifications for the app in System Settings > Notifications.

## Expiry reminder

When the first of your active roles has 5 minutes left, the app tells you once: "Your PIM roles expire in 5 minutes." It is one general reminder, not one per role. Activate the roles again if you still need them. The app has to be running (in the menu bar is fine).

## Mute notifications

The "Mute notifications" switch (below the automatic renewal switch) stops the macOS notifications from the app: the expiry reminder, renewal results and the "Still running in the menu bar" hint. Everything is still shown in the Messages bar in the window, so nothing is lost. The choice is remembered. (This only mutes the app's own messages; to silence it for good you can also use System Settings > Notifications.)

## Automatic renewal

Switch on "Re-activate automatically, 07:30 - 16:30" (next to the Activate buttons) and the app keeps your roles on while you work:

- The switch turns itself on at 07:30 (system time), or as soon as the app is running after that and before 16:30, once per day. You do not have to switch it on yourself. If you switch it off by hand it stays off for the rest of that day (also after a restart) and is on again the next day.
- The app does not extend roles early. Every role that is active while the switch is on is remembered; when it has expired the app activates it again, with the justification and ticket currently shown in the window. All remembered roles that have expired are activated in one go (it waits while one of them has less than a minute left). If Entra still counts a role as assigned for a moment after it expired, the app tries again, up to 4 attempts 45 seconds apart. The message says which roles were activated and which were not; it never reports an activation that did not happen. Expect the roles to be off for a short moment (usually under a minute) at each expiry.
- The duration is picked for you so the roles end around the end of the working day: the Duration box, but no more than the hours left until 16:30, counted up to the next whole hour. SecurityAdministrator keeps its own maximum of 2 hours (also less later in the day).
- The switch is for one working day. At 16:30 it turns itself off and tells you so; roles that expire after that are not renewed, you get the normal one-time reminder instead. The next day it switches itself on again at 07:30. You can only switch it on between 07:30 and 16:30.
- Activating by hand is never tied to these hours. Only the automatic renewal stops at 16:30.
- It re-activates every role that was active while the switch was on, also roles you switched on elsewhere, for example in the Azure portal.
- The app has to be running (in the menu bar is fine). If it is closed nothing is renewed. A Mac that sleeps does not renew either; it catches up when it wakes (within about 15 seconds).
- Roles that need approval or an MFA step cannot be renewed automatically; the message names them. Then use Activate by hand.
- Change the working hours in the window: the "From" and "Until" fields under the switch ("HH:MM", default 07:30 and 16:30; the end must be after the start, wrong times are refused). They are saved in settings.json as `workStart` and `workEnd`.

## Theme

The Dark / Light switch next to the logo changes the theme (Signal Noir); the choice is remembered.

## Files and settings

Everything is in `~/Library/Application Support/PIM Activator/`.

- `settings.json` - theme, durationHours, justification, ticketSystem, defaultTicketNumber (the prefilled number), autoRenew, excludedDurationHours, workStart, workEnd, workHoursVersion, autoRenewDay and autoRenewOffDay (managed by the app), muteNotifications (true/false, the same as the "Mute notifications" switch), excludeFromAll. The keys are the same as in the Windows and Linux editions. Edit it while the app is closed.

A ticket number you type in the window is not remembered: the next start shows defaultTicketNumber again. Your PIM roles and your sign-in are not stored: you sign in again at every start.

## Demo mode

Start the app with `--demo` (see Installing) to try the window with fake roles and no sign-in. Nothing is activated. With `--demo-soon` one role is about to expire, so you can see the expiry reminder after a few seconds.

## Troubleshooting

- macOS will not open the app: see Installing, step 2.
- Sign-in fails or the browser does not open: press "Sign in" again, or open the link from the Messages log. Close other Microsoft sign-in tabs first.
- "Sign-in timed out": the browser sign-in must be completed within 5 minutes. Press "Sign in" to try again.
- "Sign-in failed" with an AADSTS code: pass the code to IT. It comes from Microsoft Entra (for example consent or conditional access).
- A role does not show up: press "Refresh".
- No notifications: System Settings > Notifications, allow them for the app.

## Differences from the other editions

- The sign-in browser window is not closed by the app (a normal tab is used).
- The title bar is the macOS one (no theming).
- The tray is the menu bar.

## Version history of this manual

1.0.0 - first version of the macOS edition (same features as the Windows edition 1.8.4).
1.0.1 - the automatic renewal switch turns itself on at 07:30; new "Mute notifications" switch (Windows 1.8.5).
1.0.2 - no built-in app registration or tenant any more: the app asks for the client ID once and the tenant comes from the account you sign in with; the working hours of the automatic renewal are set in the window (From / Until) (Windows 1.8.6).
