# Changelog (Linux edition)

All notable changes to the Linux edition of the PIM Activator are documented here. This file is shown inside the app
(bottom left, "Changelog"). Format: Keep a Changelog, versioning: SemVer. The version comes from `VERSION`.
The Windows edition has its own `CHANGELOG.md` one folder up; it is not changed by anything here.

## [1.0.9] - 2026-12-15

### Added
- The working hours of the automatic renewal (default 07:30 - 16:30) can be changed in the window: the "From" and "Until" fields under the switch. Wrong times are refused. They are saved with the other settings.

### Changed
- The ticket system is prefilled with `Ticketsystem` instead of a product name; change it in the window.
- There is no built-in app registration (client ID) or tenant any more. The first time you press Sign in the app asks for the Application (client) ID of your Entra app registration and remembers it in `registration.json` in the settings folder. `PIM_CLIENT_ID` overrides it.
- The tenant is no longer configured: the sign-in uses the `organizations` endpoint, so the tenant is the one of the account you sign in with (the app registration must be multi-tenant). `PIM_TENANT_ID` or `"tenantId"` in `registration.json` pins it to one tenant.
- The window shows a plain "PIM Activator" logo, and the product and package names no longer carry a company name (settings folder, package, app and installer names changed accordingly).

## [1.0.8] - 2026-11-05

### Added
- The automatic renewal switch turns itself on at 07:30 system time (or when the app is running after that and before 16:30), once per day. Switching it off by hand keeps it off for the rest of that day (same as Windows 1.8.5).
- "Mute notifications" switch below the automatic renewal switch: no desktop pop-ups; messages still show in the window. Saved as `muteNotifications` in settings.json.

## [1.0.7] - 2026-11-04

### Changed
- The code now also runs on macOS (the new macOS edition in `../macos` uses it): settings folder, notification command and the "menu bar" wording are chosen by platform, and a `data/VERSION` file or the `VERSION` file next to the package can set the version (the macOS copy uses this; on Linux both give the same number). Nothing changes on Linux.

## [1.0.6] - 2026-11-03

### Changed
- Automatic renewal no longer extends roles 5 minutes before they end. Every role that is active while the switch is on is remembered; once they have expired all of them are activated again together (same as Windows 1.8.4).

## [1.0.5] - 2026-11-03

### Changed
- The "Activate all" confirmation is now a window in the app's own style (themed buttons, roles in muted text, the same look as the close question) instead of the plain Qt message box. Checked with the real Qt (2 new window checks, 36 in total).

## [1.0.4] - 2026-11-03

Same fix as Windows 1.8.2.

### Fixed
- Automatic renewal said "renewed" but the roles were not active afterwards: a request that Entra accepts (HTTP 201) can still end as Denied / Failed, wait for approval, or do nothing. The status of the request is now read, and after the renewal the roles are loaded again: a role only counts as renewed when its end time really moved later. Roles that were not extended are re-activated automatically as soon as they have expired, and the message says so instead of claiming success.
- The re-activation after expiry tries up to 4 times, 45 seconds apart (it was one attempt), because a role that has just expired can still count as assigned for a minute.

### Added
- Test hook `PIM_DEMO_EXTEND_SILENT=1` (demo mode: an extension is accepted but the end time does not move) and `PIM_SETTLE_MS` (wait before the check, default 4000; the tests set 0). 4 new tests (63 in total).

### Notes
- Not tried against a real tenant.

## [1.0.3] - 2026-11-03

Fixes for Wayland shells without their own title bar and with a late-starting tray (reported on CachyOS with the Caelestia shell).

### Fixed
- No tray icon: the icon was only shown while the window was hidden, and the app looked for a tray once, at start. The icon is now always shown, and when no tray is found at start the app looks again every 3 seconds (up to 20 times), for shells that register their tray after the app has started.
- No minimize, maximize and close buttons on Wayland compositors that draw no title bar (Hyprland, Caelestia and similar): the window now has its own three buttons at the top right. They are shown automatically on Wayland outside KDE Plasma (KWin draws its own title bar); set `windowButtons` in settings.json to `"on"` or `"off"` to force them (default `"auto"`).

### Notes
- Not tested on a real Caelestia desktop (no such machine here). The tray part depends on the shell offering a StatusNotifierItem tray; see "No tray icon" in the installation guide for a check. Unit tests pass; the real window check was not rerun in the WSL for this version.

## [1.0.2] - 2026-11-03

### Added
- Deployment package, built by `tools/build-package.sh` into `dist/`: `pim-activator-1.0.2-linux.tar.gz` (the app, `install.sh` / `uninstall.sh` / `run.sh` in the root of the unpacked folder with the executable flag set, the `PKGBUILD`, manual, installation guide, changelog and tests), `pim-activator-1.0.2-1-any.pkg.tar.zst` (the ready-made Arch package, built with `makepkg`) and a `.sha256` file for each. The script refuses to build when `docs/INSTALL.md` or the `PKGBUILD` do not match `VERSION`.
- Installation guide `docs/INSTALL.md` (also `INSTALL.md` in the package root and in `dist/`): requirements and network needs, checking the download, install for one user, as an Arch package, rolling out to several machines with an internal pacman repository, first start, a check list, update and uninstall, pre-seeding `settings.json` for a team, troubleshooting (proxy, company CA, tray, Wayland) and security notes.
- Checks for the guide and the package files in `tests/test_packaging.py`.
- `tools/wsl-deploy-test.sh`: tests the package from `dist/` the way a user would, in the Arch WSL.
- `tools/qt_check.py` is part of the package, so the real-window check can be run on any Linux.

### Notes
- Tested in Arch Linux (WSL) from the finished files: both checksums, unpacking as a normal user (the scripts keep their executable flag), `./install.sh`, the installed command (`--version`), the desktop entry (valid), starting the installed app (offscreen), the 59 unit tests (1 skipped: it needs the build script, which is not in the package) and the 34 real-window checks from the unpacked folder, `./uninstall.sh --purge`, and the Arch package with `pacman -U`, `pacman -Qi` (depends on python and pyside6) and `pacman -R` (removed cleanly).
- Not tested: an internal pacman repository with several machines (section 4C of the guide is written from the standard `repo-add` procedure), a real desktop, and a real sign-in.

## [1.0.1] - 2026-11-03

First version checked with the real Qt (PySide6) on Arch Linux.

### Fixed
- The explanation under "Sign in to see your PIM roles" was clipped (a word-wrapped label in a centred layout reports too little height); the same safeguard now covers the loading text and the text of the close question.
- The filter box had the keyboard focus when the window opened and showed a red outline; the focus now starts on the window itself.
- Desktop notifications through `notify-send` (used when the desktop has no system tray) no longer leave a process handle behind: the call runs on a thread with its output discarded.
- The desktop entry listed two menu categories (Office and Utility), so the app could show up twice in the application menu; it is in Utilities only.

### Added
- `tools/qt_check.py`: starts the real window offscreen, clicks the buttons, waits for the background work, checks 34 results and saves screenshots (`docs/screenshots`).
- `tools/wsl-test-setup.sh`, `tools/wsl-run-tests.sh`, `tools/wsl-package-test.sh`: set up an Arch Linux in WSL for testing, run all checks there, and build/install/start/remove the PKGBUILD.

### Notes
- Checked on Arch Linux in WSL (Python 3.14.9, PySide6 6.12.0, offscreen platform): the 57 unit tests, all 34 window checks with the real Qt (real buttons, real threads, filter, activation, the SecurityAdministrator button, renewal at 14:40, switch-off at 16:30, theme, narrow window, close question, Manual and Changelog windows, settings saved on close), and the PKGBUILD (built with makepkg, installed, version printed, desktop entry validated, app started and kept running, removed cleanly).
- NOT checked: a real desktop (KDE Plasma tray icon, notifications, window focus on Wayland, the title bar), a real browser sign-in and a real tenant. The offscreen platform has no tray (the fallback without a tray was what ran).

## [1.0.0] - 2026-11-03

First release of the Linux edition (CachyOS / Arch, KDE Plasma; other desktops should work). Same features as the Windows edition 1.8.1.

### Added
- The window in the "Signal Noir" theme (dark and light, the switch is remembered) with the logo: logo and status card on top, role chips in "Directory roles" and "Groups" (amber dot = eligible, green dot with the time left = active, red outline and check = ticked), the activation panel, a collapsible Messages bar with a session log, and the Manual and Changelog links.
- Sign-in with the button (never automatic): browser sign-in with authorization code + PKCE and a redirect to `http://localhost`, the same app registration and scopes as the Windows edition; the sign-in link is in the Messages log if no browser opens.
- Activate selected, Activate all (with a confirmation) and the extra button for the role "Activate all" skips (SecurityAdministrator, 2 hours, `excludedDurationHours`); one call per duration, so ticking it together with other roles also gives it 2 hours; per-role failure reasons (approval, MFA, ticket, duration, already assigned).
- Duration, justification, ticket number (prefilled 12345) and ticket system (prefilled Ticketsystem).
- Splash screen shown first, before the app loads.
- System tray: minimize hides to the tray, a question when closing (keep in tray / close app / cancel), notifications at the tray (with `notify-send` as the fallback on desktops without a tray; without a tray, closing quits).
- One-time expiry reminder 5 minutes before the first active role expires.
- Automatic renewal 07:30 - 16:30: extends roles 5 minutes before they expire (roles that cannot be extended are activated again once after they expire); the duration is the Duration box or fewer hours so it ends around 16:30 (12:30-13:29 at most 4 h, 13:30-14:29 3 h, 14:30-15:29 2 h, 15:30-16:29 1 h; SecurityAdministrator at most 2 h); the switch turns itself off at 16:30, is for one day only, and cannot be switched on outside the working hours; manual activation is never limited.
- `--demo` and `--demo-soon` (fake roles, no sign-in), `--version`.
- Packaging for Arch: a `PKGBUILD` (`makepkg -si`), `install.sh` / `uninstall.sh` for a user install under `~/.local`, a desktop entry and icons in all sizes, `run.sh` to run from the source folder.
- Settings in `~/.config/pim-activator/settings.json` with the same keys as the Windows edition.

### Notes
- Checked on Windows (the build machine has no Linux): 28 tests of the logic against a fake Microsoft sign-in and Graph server (PKCE verifier and challenge, the exact request bodies, paging, sorting, duplicates, refresh after a 401, failure reasons, the renewal rules and the working-day edges), 22 tests that run the whole window code against a stand-in for Qt (sign-in, activation, renewal, end of day, reminder, tray and close paths, painting code), and the install, launcher and uninstall scripts in a temporary prefix.
- NOT yet run with the real Qt (PySide6) on Linux, and not tried against a real tenant. The first start on CachyOS may show layout or Qt-call problems that the stand-in cannot reveal; see "Checking a new build" in the manual.
