# PIM Activator - macOS installation and deployment guide

Guide for version 1.0.2 (belongs to app version 1.0.2). For using the app, see `docs/MANUAL.md` (also shown inside the app).

## What you get

| File | What it is |
| --- | --- |
| `PIM-Activator-1.0.2-macos-arm64.dmg` | The app for Apple Silicon Macs (M1 and newer). |
| `PIM-Activator-1.0.2-macos-x86_64.dmg` | The app for Intel Macs. A build only exists for the Mac it was built on, so build both if you have both kinds. |
| `*.sha256` | The checksum of each `.dmg`. |

The app needs macOS 12 or newer. Nothing else has to be installed: Python and Qt are inside the app.

## Checking the download

```
shasum -a 256 -c PIM-Activator-1.0.2-macos-arm64.dmg.sha256
```

It must print `OK`.

## Installing for one user

1. Open the `.dmg` and drag "PIM Activator" onto Applications.
2. First start: right-click the app in Applications, choose Open, then Open again. macOS asks once because the app is not notarized by Apple. If it says the app is damaged (a downloaded file that carries the quarantine flag), run:
   `xattr -dr com.apple.quarantine "/Applications/PIM Activator.app"`
3. Check the window without signing in: `"/Applications/PIM Activator.app/Contents/MacOS/PIM Activator" --demo`. The version is shown by `--version` (prints `PIM Activator 1.0.2`).
4. Sign in from the app: it opens your default browser at `login.microsoftonline.com` and the browser returns to `http://localhost:<port>` on your own Mac. After that the app calls `graph.microsoft.com`. Nothing is stored on disk except the settings.

Remove it by moving the app to the Bin. The settings are in `~/Library/Application Support/PIM Activator/`; delete that folder to remove them too.

## Rolling out to several Macs

- The app is only ad-hoc signed. For a rollout without the Gatekeeper question, sign it with a Developer ID certificate and notarize it (needs an Apple Developer account):
  1. `PIM_SIGN_IDENTITY="Developer ID Application: <name> (<team id>)" sh packaging/build-app.sh` signs the app with that identity instead of ad-hoc.
  2. `xcrun notarytool submit dist/<the .dmg> --keychain-profile <profile> --wait`
  3. `xcrun stapler staple dist/<the .dmg>`
- Distribute the `.dmg` with your management tool (Jamf, Intune, Kandji): install the app into /Applications. Apps deployed by an MDM are not quarantined, so step 2 above is not needed there.
- Network: the app needs `login.microsoftonline.com` and `graph.microsoft.com` (HTTPS). A proxy set in macOS network settings is used. The sign-in redirect uses `localhost` only.
- Settings for a team (justification, ticket system, working hours, excluded roles) are in `settings.json` (see the manual); place the file in `~/Library/Application Support/PIM Activator/` before the first start.

## Building the app (maintainers)

The app cannot be built on Windows or Linux. On a Mac with Python 3 and internet access, from the `macos` folder (copy the whole folder, or unzip `pim-activator-macos-source.zip`):

```
sh packaging/build-app.sh
```

It makes a clean virtual environment, installs PySide6 and PyInstaller, builds `PIM Activator.app`, signs it, starts it once with `--version`, and writes the `.dmg`, its checksum and this guide to `dist/`. The folder is self-contained: `pim_activator/` (the code) and `resources/` (logos, icons) are in it, so it can be copied to a Mac as it is. The code is a copy of the Linux edition's; maintainers refresh it with `sh packaging/sync-code.sh` (inside the full repository). The version number comes from `VERSION`.

To run it from the source without building: `python3 -m pip install PySide6` and then `sh run.sh --demo`.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| "cannot be opened because the developer cannot be verified" | Right-click > Open, or the `xattr` command above. |
| No menu-bar icon | The icon appears at the top right while the app runs; if the menu bar is crowded it can hide behind the notch or another icon. |
| No notifications | System Settings > Notifications: allow them for the app (they may be listed as "Script Editor" or "osascript" when the menu-bar icon is not available). |
| Sign-in does not finish | Press "Sign in" again; check that nothing blocks `localhost`; pass any AADSTS code to IT. |
