# PIM Activator, Linux edition - installation and deployment guide

Guide for version 1.0.9 (belongs to app version 1.0.9). For using the app, see `docs/MANUAL.md` (also shown inside the app).

## 1. What you get

| File | What it is |
|---|---|
| `pim-activator-1.0.9-linux.tar.gz` | The deployment package: the app, the install scripts, the Arch `PKGBUILD`, the manual, the tests. Works on any Linux with Python 3 and PySide6; made for CachyOS and other Arch-based systems with KDE Plasma. |
| `pim-activator-1.0.9-1-any.pkg.tar.zst` | The same app as a ready-made Arch package (`pacman -U`). Use this to roll out to several Arch / CachyOS machines. |
| `*.sha256` | Checksums of the two files above. |

The app is plain Python (standard library) plus Qt (PySide6). Nothing is compiled, nothing runs as root, and it never stores a password or a token on disk.

## 2. Requirements

- **System:** CachyOS, Arch Linux or another Arch-based system. Other distributions work too if they have Python 3.9 or newer and PySide6 (Qt 6); the package install (section 4B and 4C) is Arch-only.
- **Packages:** `python` and `pyside6` (`sudo pacman -S python pyside6`). Optional: `libnotify` for desktop notifications on desktops without a system tray.
- **A web browser** set as the default (`xdg-settings get default-web-browser`). The sign-in happens in the browser.
- **Network:** outbound HTTPS to `login.microsoftonline.com` and `graph.microsoft.com`. The sign-in comes back to `http://localhost` on a random port of the same machine, so loopback must not be blocked.
- **Microsoft Entra:** nothing to set up. The app uses the same app registration, permissions and consent as the Windows edition, and the user needs their own PIM-eligible roles.

## 3. Check the download

In the folder with the files:

```bash
sha256sum -c pim-activator-1.0.9-linux.tar.gz.sha256
```

```bash
sha256sum -c pim-activator-1.0.9-1-any.pkg.tar.zst.sha256
```

Each must say `OK`. The files are not code-signed.

## 4. Install

Pick one way. A is the quickest for one person, B and C are the clean ways for a managed set of machines.

### 4A. For one user (no root for the app itself)

```bash
sudo pacman -S python pyside6
```

```bash
tar xzf pim-activator-1.0.9-linux.tar.gz
```

```bash
cd pim-activator-1.0.9
```

```bash
./install.sh
```

This installs under `~/.local` and adds **PIM Activator** to the application menu (Utilities). If `install.sh` is not executable (copied through Windows or a USB stick), start it with `sh install.sh`. The script stops with a clear message if Python or PySide6 is missing. If `~/.local/bin` is not in your `PATH`, start the app from the menu or run `~/.local/bin/pim-activator`.

Without installing, you can also run it straight from the folder: `./run.sh`.

### 4B. As an Arch package, one machine

Use the ready-made package:

```bash
sudo pacman -U pim-activator-1.0.9-1-any.pkg.tar.zst
```

`pacman` installs `python` and `pyside6` as dependencies. Or build the package yourself from the archive:

```bash
cd pim-activator-1.0.9/packaging
```

```bash
makepkg -si
```

(`makepkg` needs the `base-devel` group and must not be run as root.)

### 4C. Rolling out to several machines

Build or take the `.pkg.tar.zst` once and put it in a small repository that all machines can reach (a shared folder or an internal web server):

```bash
mkdir -p /srv/pim-repo
```

```bash
cp pim-activator-1.0.9-1-any.pkg.tar.zst /srv/pim-repo/
```

```bash
repo-add /srv/pim-repo/pim.db.tar.gz /srv/pim-repo/pim-activator-1.0.9-1-any.pkg.tar.zst
```

On every machine add this to `/etc/pacman.conf` (the package is not signed, hence `Optional TrustAll`; use your own signing if your policy requires it):

```
[pim]
SigLevel = Optional TrustAll
Server = file:///srv/pim-repo
```

(use `Server = https://your-server/pim-repo` for a web server), then:

```bash
sudo pacman -Sy pim-activator
```

Updates later: copy the new package into the folder, run `repo-add` again, and each machine updates with `sudo pacman -Syu`.

For machines where users must not install anything themselves, pre-seeding the settings (section 8) is the only per-user step that is useful; everything else is the same for everyone.

## 5. First start

1. Start **PIM Activator** from the application menu (or run `pim-activator`). A splash screen shows, then the window opens signed out.
2. Try `pim-activator --demo` first if you want to look around without signing in: it shows fake roles and activates nothing.
3. Press **Sign in**. The default browser opens. The user signs in with their admin account and approves the permissions if asked. If no browser opens, the link is in the **Messages** log at the bottom of the window.
4. The roles appear as chips. Tick roles and press **Activate selected**, or use **Activate all**. See the manual for the rest (SecurityAdministrator button, automatic renewal 07:30 - 16:30, tray, reminder).

## 6. Check that the installation is good

```bash
pim-activator --version
```

Prints `PIM Activator 1.0.9`.

```bash
pim-activator --demo
```

Opens the window with fake data. Check: the splash screen, the window in both themes (Dark / Light switch), **Sign in** loads 13 demo roles, clicking a chip ticks it, **Activate selected** works, minimizing hides the window to the tray (KDE) and a click on the tray icon brings it back.

To run the automatic tests (no window opens), from the unpacked folder:

```bash
python3 -m unittest discover -s tests -t .
```

Everything must say `OK`.

## 7. Update and uninstall

- **Update:** install the new package (4B / 4C), or unpack the new archive and run `./install.sh` again (it replaces the old version and keeps the settings).
- **Uninstall, package:** `sudo pacman -R pim-activator`.
- **Uninstall, user install:** run `./uninstall.sh` from the unpacked folder (add `--purge` to remove the settings as well).

The settings of each user are never touched by installing, updating or removing the app (unless `--purge`).

## 8. Settings, and defaults for a team

Each user has `~/.config/pim-activator/settings.json` (created on first use). To give new users sensible defaults, place a file like this there before the first start, for example from a login script or your provisioning:

```json
{
  "theme": "dark",
  "durationHours": 4,
  "justification": "Admin work",
  "ticketSystem": "Ticketsystem",
  "defaultTicketNumber": "12345",
  "workStart": "07:30",
  "workEnd": "16:30",
  "excludeFromAll": ["SecurityAdministrator*"]
}
```

Meaning of the keys is in the manual ("Files and settings"). The keys are the same as in the Windows edition. Do not pre-set `autoRenew`: the automatic renewal is a per-day opt-in that each user switches on.

## 9. Troubleshooting

| Problem | What to do |
|---|---|
| `PySide6 is missing` | `sudo pacman -S pyside6` |
| The app starts but no browser opens at sign-in | Open the link from the Messages log. Check `xdg-settings get default-web-browser`. |
| "Sign-in timed out" | The sign-in must be finished within 5 minutes. Press **Sign in** again. |
| `AADSTS...` error | A message from Microsoft Entra (consent, conditional access, blocked user): give the code to the Entra administrator. |
| Sign-in fails with a network or certificate error | Behind a proxy: set `https_proxy` (and `no_proxy`) in the environment of the app. With TLS inspection: install the company root CA in the system store (`sudo trust anchor --store company-ca.crt`); the app uses the system store. |
| No tray icon (Caelestia / Hyprland) | Check that the shell's tray is on, then that something offers the tray service: `busctl --user list \| grep -i StatusNotifier` should show `org.kde.StatusNotifierWatcher`. The app looks for it for about a minute after start. |
| No minimize / maximize / close buttons (Wayland without a title bar) | The window shows its own buttons at the top right automatically outside KDE. Force them with `"windowButtons": "on"` in `~/.config/pim-activator/settings.json` (close the app first). |
| No tray icon (GNOME) | Install the "AppIndicator and KStatusNotifierItem Support" extension. Without a tray, closing the window quits the app and reminders come as desktop notifications (needs `libnotify`). |
| The window does not come to the front (Wayland) | The compositor decides which window may take focus. Click the app in the panel or the tray icon. |
| Reminders and automatic renewal do not happen | They need the app to be running. Keep it in the tray (minimize it) instead of closing it. |

## 10. Security notes

- The app stores no password and no token on disk; the sign-in lives in memory and is gone when the app closes.
- It only talks to `login.microsoftonline.com` and `graph.microsoft.com` (and to itself on `localhost` for the sign-in answer). It uses the sign-in method meant for desktop apps (authorization code with PKCE); the state value and the PKCE verifier are checked.
- The settings file contains no secrets.
- Nothing runs with extra privileges. The package only installs files under `/usr`.
- The files are not code-signed. Verify the checksums (section 3) and keep the files in a place only administrators can change.

## 11. Support and versions

Version and changelog are shown in the app (**Changelog**) and in `CHANGELOG.md`. The Windows edition has its own version numbers; this edition has the same features as Windows 1.8.1. When reporting a problem, include `pim-activator --version`, the desktop (KDE Plasma / GNOME, X11 / Wayland), and the text from the Messages log.
