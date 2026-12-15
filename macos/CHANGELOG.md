# Changelog (macOS edition)

All notable changes to the macOS edition of the PIM Activator are documented here. This file is shown inside the app
(bottom left, "Changelog"). Format: Keep a Changelog, versioning: SemVer. The version comes from `VERSION`.
The Windows and Linux editions have their own changelogs one folder up; they are not changed by anything here.

## [1.0.2] - 2026-12-15

### Added
- The working hours of the automatic renewal (default 07:30 - 16:30) can be changed in the window: the "From" and "Until" fields under the switch. Wrong times are refused. They are saved with the other settings.

### Changed
- The ticket system is prefilled with `Ticketsystem` instead of a product name; change it in the window.
- There is no built-in app registration (client ID) or tenant any more. The first time you press Sign in the app asks for the Application (client) ID of your Entra app registration and remembers it in `registration.json` in the settings folder. `PIM_CLIENT_ID` overrides it.
- The tenant is no longer configured: the sign-in uses the `organizations` endpoint, so the tenant is the one of the account you sign in with (the app registration must be multi-tenant). `PIM_TENANT_ID` or `"tenantId"` in `registration.json` pins it to one tenant.
- The window shows a plain "PIM Activator" logo, and the product and package names no longer carry a company name (settings folder, package, app and installer names changed accordingly).

## [1.0.1] - 2026-11-05

### Added
- The automatic renewal switch turns itself on at 07:30 system time (or when the app is running after that and before 16:30), once per day. Switching it off by hand keeps it off for the rest of that day (same as Windows 1.8.5).
- "Mute notifications" switch below the automatic renewal switch: no macOS notifications from the app; messages still show in the window. Saved as `muteNotifications` in settings.json.

## [1.0.0] - 2026-11-04

### Added
- First macOS edition. It is the Linux edition's code (Python + Qt/PySide6, Linux 1.0.7) with a macOS build: `packaging/build-app.sh` makes `PIM Activator.app` and a `.dmg` with PyInstaller (it has to run on a Mac).
- Same features as the Windows edition 1.8.4: sign-in in the browser, eligible roles and PIM groups as chips, Activate selected / Activate all, the SecurityAdministrator button, automatic renewal (07:30 - 16:30, roles are activated again after they expire), expiry reminder, light and dark theme.
- The tray icon is a menu-bar icon on macOS; minimizing or closing to it keeps the app running, and a click on the Dock icon brings the window back.
- Settings are in `~/Library/Application Support/PIM Activator/settings.json`; notifications use the macOS notification centre.

### Not tested
- Built and checked on Windows/Linux only (unit tests of the shared logic, the real Qt on Linux). The macOS app itself, the menu-bar icon, notifications and the build script have not been run on a Mac yet.
