<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="assets/logo.png">
  <img src="assets/logo.png" alt="PIM Activator" width="380">
</picture>

# PIM Activator

**Activate your Microsoft Entra PIM roles in one click, on Windows, Linux and macOS.**

[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows&logoColor=white)](#-windows)
[![Linux](https://img.shields.io/badge/Linux-Arch%20%7C%20any%20distro-FCC624?logo=linux&logoColor=black)](#-linux)
[![macOS](https://img.shields.io/badge/macOS-12%2B-000000?logo=apple&logoColor=white)](#-macos)
[![Entra ID](https://img.shields.io/badge/Microsoft-Entra%20PIM-D21523)](#-how-it-works)
[![Theme](https://img.shields.io/badge/theme-Signal%20Noir-FF2E93)](#-features)
[![License: GPL v3](https://img.shields.io/badge/license-GPLv3-blue)](LICENSE)

[Features](#-features) · [Screenshots](#-screenshots) · [Install](#-install) · [How it works](#-how-it-works) · [Build from source](#-build-from-source) · [Project layout](#-project-layout)

</div>

---

## Why

Privileged Identity Management is great for security and tedious for admins: open the portal, find the role, type a justification, wait, repeat for every role, and do it all again when the activation expires mid-task.

**PIM Activator** puts every eligible Entra directory role and PIM-enabled group in one window. Tick the roles you need (or press *Activate all*), and you are done. It can even renew them for you during your working day.

## ✨ Features

| | |
|---|---|
| 🔑 **One-click activation** | All your eligible directory roles and groups as chips. Activate the selected ones, or all of them at once. |
| 🛡️ **Safe by default** | No automatic sign-in: you press *Sign in*. Sensitive roles (default `SecurityAdministrator*`) are skipped by *Activate all* and get their own button with a shorter duration. |
| 🔁 **Auto-renew for your working day** | Switches itself on at the start of your work hours, re-activates roles after they expire and switches itself off at the end of the day. **Set the hours (From / Until, default 07:30 - 16:30) right in the window.** Manual activation is never limited by these hours. |
| 🎫 **Ticket support** | Justification, ticket number and ticket system are sent along with every request (for roles that require a ticket). |
| 🔔 **Quiet reminders** | System tray / menu bar icon and a one-time expiry reminder. A *Mute notifications* switch keeps everything inside the window. |
| 🌗 **Signal Noir theme** | Dark and light variant, remembered between runs. |
| 🚀 **Instant splash** | Native splash on Windows that appears before the UI framework loads. |
| 📦 **No runtime to install on Windows** | A single `.exe`, built with the .NET Framework compiler that ships with Windows. No PowerShell at run time. |
| 🧪 **Demo mode** | `--demo` runs the whole app against fake data. No tenant needed to try it. |

## 🖼️ Screenshots

<div align="center">

| Windows | Linux |
|:---:|:---:|
| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/windows-dark.png"><source media="(prefers-color-scheme: light)" srcset="docs/screenshots/windows-light.png"><img src="docs/screenshots/windows-dark.png" alt="PIM Activator on Windows" width="320"></picture> | <picture><source media="(prefers-color-scheme: dark)" srcset="linux/docs/screenshots/linux-2-signed-in.png"><source media="(prefers-color-scheme: light)" srcset="linux/docs/screenshots/linux-2-signed-in-light.png"><img src="linux/docs/screenshots/linux-2-signed-in.png" alt="PIM Activator on Linux" width="320"></picture> |

*The screenshots follow your GitHub theme (dark or light). The app has the same two themes, switchable in its header.*

</div>

## 📥 Install

Ready-made builds are attached to each release. Pick your platform:

### 🪟 Windows

1. Download `PimActivator-<version>.exe` (or the `.zip`).
2. Double-click it. That is all: there is no installer.
3. Press **Sign in**. The first time, enter your app registration's client ID (see [below](#your-app-registration-no-tenant-setup)), finish the sign-in in your browser, choose your roles.

Requires Windows 10 or 11 with .NET Framework 4.8 (included in Windows 10 1903+ and Windows 11). Try it first with `PimActivator.exe --demo`.

### 🐧 Linux

Built with Python 3 and Qt (PySide6). Tested on Arch Linux / KDE Plasma.

**Arch / CachyOS / Manjaro**

```sh
sudo pacman -U pim-activator-<version>-1-any.pkg.tar.zst
```

**Any other distribution** (installs for the current user)

```sh
tar xzf pim-activator-<version>-linux.tar.gz
cd pim-activator-<version>
./install.sh
```

Needs Python 3.9+ and `PySide6`. See [`linux/docs/INSTALL.md`](linux/docs/INSTALL.md) for the full guide, including uninstalling.

### 🍎 macOS

The `.app` / `.dmg` has to be built on a Mac (PyInstaller cannot cross-build). It takes one command:

```sh
unzip pim-activator-<version>-macos-source.zip -d pim-activator-macos
cd pim-activator-macos
sh packaging/build-app.sh
```

The result lands in `dist/`. The app is ad-hoc signed; see [`macos/docs/INSTALL.md`](macos/docs/INSTALL.md) for Developer ID signing and notarising. You can also run the **Build macOS app** workflow from the Actions tab to get the `.dmg` as a build artifact.

> **Checksums:** every download has a `.sha256` file next to it. The Linux package is not signed.

## ⚙️ How it works

```mermaid
flowchart LR
    A[Sign in button] --> B[Browser sign-in<br/>OAuth code + PKCE]
    B --> C[Microsoft Graph<br/>eligible roles and groups]
    C --> D[Roles as chips]
    D --> E[Activate selected / all]
    E --> F[Graph role-assignment<br/>schedule requests]
    F --> G[Auto-renew after expiry]
```

- Sign-in uses the **authorization-code flow with PKCE** through your normal browser. No password is ever typed into or stored by the app.
- Roles are listed and activated with plain **Microsoft Graph REST** calls. There is no PowerShell module involved.
- Settings (theme, hours, excluded roles, ticket defaults) are stored in a small `settings.json` per user:
  - Windows: `%LOCALAPPDATA%\PimActivator`
  - Linux: `~/.config/pim-activator/`
  - macOS: `~/Library/Application Support/PIM Activator`

### Settings you may want to change

| Setting | Default | What it does |
|---|---|---|
| `excludeFromAll` | `SecurityAdministrator*` | Roles that *Activate all* skips |
| `excludedDurationHours` | `2` | Duration used for the excluded roles |
| `workStart` / `workEnd` | `07:30` / `16:30` | Hours in which auto-renew may run (also editable in the window: *From* / *Until*) |
| `ticketSystem` | `Ticketsystem` | Prefilled ticket system |

### Your app registration, no tenant setup

The app has **no built-in client ID and no tenant setting**:

- **Client ID:** the first time you press *Sign in*, the app asks for the Application (client) ID of your Entra app registration and remembers it.
- **Tenant:** nothing to configure. The sign-in uses the `organizations` endpoint, so the tenant is the one of the account you sign in with.

That means you need an **Entra app registration** first. One-time setup in the [Entra admin center](https://entra.microsoft.com) under *App registrations > New registration*:

1. **Supported account types:** *Accounts in any organizational directory (Any Microsoft Entra ID tenant - Multitenant)*. This is what lets the sign-in choose the tenant.
2. **Authentication:** add a platform **Mobile and desktop applications** with the redirect URI `http://localhost`, and set **Allow public client flows** to *Yes*. The app signs in with PKCE and has no client secret.
3. **API permissions:** add these **delegated** Microsoft Graph permissions:

   | Permission | Used for |
   |---|---|
   | `RoleEligibilitySchedule.Read.Directory` | List your eligible directory roles |
   | `RoleAssignmentSchedule.ReadWrite.Directory` | Activate directory roles and read the active ones |
   | `RoleManagement.ReadWrite.Directory` | Role management calls for activation |
   | `PrivilegedEligibilitySchedule.Read.AzureADGroup` | List your eligible PIM groups |
   | `PrivilegedAssignmentSchedule.ReadWrite.AzureADGroup` | Activate PIM groups and read the active ones |
   | `Directory.Read.All` | Resolve role and group names |

   The app also requests the standard `openid`, `profile` and `offline_access` scopes (sign-in, your account name and staying signed in).
4. **Admin consent:** these permissions need admin consent, so a Global Administrator or Privileged Role Administrator has to grant it in each tenant that will use the app (*API permissions > Grant admin consent*). Until then the sign-in shows a consent error.
5. Copy the **Application (client) ID** and enter it the first time the app asks.

Nothing else is needed: no client secret, no certificate, no application permissions. The app can only do what the signed-in account is already allowed to do in PIM (it activates your own eligible roles and groups). The list lives in `GraphAuth.Scopes` (`src/GraphWorker.cs`) and `SCOPES` (`linux/pim_activator/graph.py`); if you change one, change the other.

Optional overrides, for scripted or managed installs:

```powershell
$env:PIM_CLIENT_ID = "<your app registration (client) id>"   # skips the first-run question
$env:PIM_TENANT_ID = "<tenant id or domain>"                 # pins the sign-in to one tenant
```

or a `registration.json` in the settings folder: `{ "clientId": "...", "tenantId": "..." }`. Environment variables win over the file. Demo mode (`--demo`) needs neither.

## 🔧 Build from source

**Windows** (no SDK needed, the .NET Framework compiler is enough)

```powershell
./build.ps1
# -> dist/PimActivator-<version>.exe
```

**Linux**

```sh
cd linux
./run.sh --demo                                 # run from source
python -m unittest discover -s tests -t .       # unit tests
sh tools/build-package.sh                       # build the tarball and Arch package (Arch + makepkg)
```

**macOS** (on a Mac)

```sh
sh macos/packaging/build-app.sh
python3 macos/tests/test_macos.py
```

`tools/make-logo.ps1` regenerates the logos, `linux/tools/make-icons.ps1` the Linux icon set.

## 🗂️ Project layout

```
.
├── src/              Windows app (C#, WPF + native splash, Graph worker)
├── assets/           Logos and the Windows icon
├── docs/             Windows manual and screenshots
├── linux/            Linux edition (Python + Qt): code, tests, packaging, docs
├── macos/            macOS edition (copy of the Linux code + PyInstaller build)
├── tools/            Logo generator
├── build.ps1         Windows build script
└── .github/          GitHub Actions workflow for the macOS build
```

Each edition has its own `VERSION`, `CHANGELOG.md` and manual.

## ✅ Status

| Edition | Version | Tested |
|---|---|---|
| Windows | see [`VERSION`](VERSION) | Build, demo mode, sign-in redirect |
| Linux | see [`linux/VERSION`](linux/VERSION) | 66 unit tests, real Qt window checks on Arch (WSL), package install |
| macOS | see [`macos/VERSION`](macos/VERSION) | Shared logic and real Qt on Linux; **the macOS build itself is untested** |

Not yet verified with a real tenant sign-in and a real role activation on any platform. Try it in demo mode first, then with a non-critical role.

## 📜 License

[GNU GPL v3](LICENSE). Free software: you can use, study, share and change it. If you distribute a modified version, you must make its source available under the same licence.

## ⚠️ Disclaimer

This is an unofficial tool and is not affiliated with Microsoft. *Microsoft*, *Entra* and *Azure* are trademarks of Microsoft Corporation. Activating privileged roles has security implications: use it according to your organisation's policy.

