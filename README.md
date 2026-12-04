<div align="center">

# 🛡️ NEXIS

**Linux system management, diagnostics & recovery toolkit**

A modular platform for managing, diagnosing, maintaining and recovering your system.
Built for **CachyOS / Arch Linux**.

![Status](https://img.shields.io/badge/status-beta%201-orange?style=for-the-badge)
![Version](https://img.shields.io/badge/source-v9.5.0-blue?style=for-the-badge)
![Python](https://img.shields.io/badge/python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![GTK4](https://img.shields.io/badge/GTK4-libadwaita-4A86CF?style=for-the-badge&logo=gtk&logoColor=white)
![Arch](https://img.shields.io/badge/Arch-CachyOS-1793D1?style=for-the-badge&logo=archlinux&logoColor=white)

[Features](#-features) · [Architecture](#-architecture) · [Recovery](#-recovery-system) · [Compatibility](#-compatibility) · [Tech](#-tech-stack)

</div>

---

> [!NOTE]
> This document describes the implementation in the **NEXIS v9.5.0** source snapshot. The project is under active development. A feature existing in the code does not mean every hardware configuration or distribution has been independently validated.

## 💡 What is NEXIS?

NEXIS combines a **graphical desktop app** with an **independent recovery engine**. The app handles everyday management. The engine inspects system state, finds critical problems, builds a repair plan, and runs repairs only after you confirm.

It is not just a front end for installing packages. The recovery side has its own CLI, state collectors, diagnosis logic, repair planner, executor, snapshot manager and reporter.

## ✨ Features

<table>
<tr>
<td width="33%" valign="top">

### 📦 Apps & Packages
Categorized catalog (browsers, dev tools, media, communication, system tools) with search, install, update and removal. Batch install for gaming and utility groups.

</td>
<td width="33%" valign="top">

### 🎮 Gaming
Lutris, Heroic, Wine, ProtonUp-Qt, SteamTinkerLaunch, MangoHud and GameMode, with one-click batch install.

</td>
<td width="33%" valign="top">

### 🍷 Windows Compat
Wine + Winetricks, ProtonGE, Bottles and PlayOnLinux in one place.

</td>
</tr>
<tr>
<td width="33%" valign="top">

### 🖥️ GPU Drivers
Detects NVIDIA, AMD and Intel GPUs via `lspci`. Applies CachyOS hardware profiles through `chwd`.

</td>
<td width="33%" valign="top">

### 🔧 System Fixes
Wi-Fi, Bluetooth, audio (PipeWire), clock sync, printers, boot (initramfs), cleanup and display fixes.

</td>
<td width="33%" valign="top">

### ⚡ Power & Services
Sleep and screen timeout, TLP, auto-cpufreq, and a manager for key systemd services.

</td>
</tr>
<tr>
<td width="33%" valign="top">

### 🗂️ Package Backup
Back up and restore explicitly installed pacman and AUR package lists separately.

</td>
<td width="33%" valign="top">

### 🩺 Diagnostics
Run a system scan and export reports as `.md`, `.txt` or `.html`.

</td>
<td width="33%" valign="top">

### ↩️ History & Undo
Operation history, progress banners, cancellable tasks, and undo for operations that register one.

</td>
</tr>
</table>

Also included: global search across apps, fixes and drivers, an integrated terminal panel, and a sudo authentication flow that gates privileged actions.

<details>
<summary><b>📋 Full application catalog</b></summary>

| Category | Apps |
|---|---|
| Gaming | Discord, Steam |
| Entertainment | Spotify, VLC, Kodi, Stremio |
| Productivity & creative | VS Code, Obsidian, LibreOffice, GIMP, Inkscape, Blender |
| Browsers | Firefox, Brave, Chromium, Vivaldi, Opera |
| System tools | Timeshift, GParted, HardInfo, Neofetch, Stacer, Flatpak, htop, btop, OpenRGB, EasyEffects |
| Communication | Telegram, Signal, Slack, Zoom, Element |
| Dev & infrastructure | Docker, Node.js, Python, Rust, Go, PostgreSQL, MySQL/MariaDB, Redis, Jenkins |
| Multimedia | Kdenlive, OBS Studio, Audacity, HandBrake, MKVToolNix |

</details>

<details>
<summary><b>🔧 System fixes in detail</b></summary>

| Fix | What it does |
|---|---|
| Bluetooth | Enables the service, unblocks via `rfkill`, restarts it. Advanced mode also reloads kernel modules. |
| Wi-Fi | Restarts NetworkManager, unblocks via `rfkill`. Advanced mode adds hardware checks and a network scan. |
| No sound | Checks PipeWire, `pipewire-pulse`, `pipewire-alsa`, WirePlumber. PulseAudio fallback included. |
| Advanced audio | PipeWire buffer config, Intel HDA power-saving, firmware packages, initramfs rebuild, XRUN inspection, ASUS-specific step. May need a reboot. |
| Boot issues | Rebuilds initramfs with `mkinitcpio -P`. Reboot required. |
| Wrong clock | Enables NTP and `systemd-timesyncd`. |
| Printer | Installs and starts CUPS, management at `http://localhost:631`. |
| NVIDIA DRM modeset | Adds `nvidia_drm.modeset=1` to the GRUB configuration path. |
| Screen tearing | Installs `picom` with a VSync config. **X11 only.** |
| Max refresh rate | Detects connected displays and applies the highest supported rate. |
| Secure Boot warning | Checks status and warns about NVIDIA DKMS signing. Diagnostic only. |
| Advanced cleanup | Pacman and AUR cache, orphan packages, journal limited to about 100 MB, thumbnail cache. |

</details>

<details>
<summary><b>⚙️ Managed services</b></summary>

| Service | Unit | Purpose |
|---|---|---|
| NetworkManager | `NetworkManager` | Network connectivity |
| Bluetooth | `bluetooth` | Bluetooth devices |
| CUPS | `cups` | Printing |
| SSH Daemon | `sshd` | Remote access |
| Reflector | `reflector` | Mirror-list updates |

</details>

## 🏗️ Architecture

NEXIS has two separate parts. The recovery engine does **not** depend on the GUI, which matters when the desktop itself is broken.

<table>
<tr>
<td width="50%" valign="top">

### 🖼️ Desktop Application
GTK4 + libadwaita + PyGObject.

- Presents management features
- Runs package and system commands
- Handles sudo authentication
- Runs background tasks via threads
- Installs and removes the Recovery subsystem

</td>
<td width="50%" valign="top">

### 🧠 NEXIS Core (`nexis-core`)
Independent Python package with its own CLI.

- Collects system state
- Diagnoses and plans repairs
- Executes confirmed repairs
- Manages snapshots and reports
- Runs boot checks and Plasma monitoring

</td>
</tr>
</table>

`nexis-core` is embedded in the main app as a Base64-encoded ZIP and is deployed during Recovery installation. Archive members are validated, and unsafe paths are rejected.

## 🚑 Recovery System

### How a repair runs

```mermaid
flowchart TD
    A[System] --> B[State Collection]
    B --> C[State Checker]
    C --> D[Diagnoser]
    D --> E[Planner]
    E --> F{User confirmation}
    F -->|Skip| X[Leave without changes]
    F -->|Confirm| G[Pre-repair snapshot]
    G --> H[Executor]
    H --> I[Reporter]
```

> [!IMPORTANT]
> Finding a problem is never treated as permission to change the system. High-risk steps, like kernel or bootloader reinstall, get extra confirmation, and a snapshot is taken before any repair.

<table>
<tr>
<td width="33%" valign="top">

### 🔍 Boot-time health check
One-shot service after `multi-user.target`, runs as `nobody` with a short timeout. Silent when healthy. On a critical finding it opens the recovery TTY.

</td>
<td width="33%" valign="top">

### 🖥️ KDE Plasma watch
Monitors `plasmashell` and `KWin`. On a persistent crash it can open recovery on TTY1 with recent crash info and a skip option.

</td>
<td width="33%" valign="top">

### 📸 Snapshots
Structured JSON records of system state, with retention pruning. **Not** a disk image or personal-file backup.

</td>
</tr>
</table>

### Supported bootloaders

![Limine](https://img.shields.io/badge/Limine-supported-success) ![GRUB](https://img.shields.io/badge/GRUB-supported-success) ![systemd-boot](https://img.shields.io/badge/systemd--boot-supported-success)

NEXIS detects the active bootloader and adds a recovery entry to it. It never formats or creates an EFI partition, and it does not install an unrelated bootloader.

<details>
<summary><b>⌨️ Recovery CLI commands</b></summary>

| Command | Purpose |
|---|---|
| `boot-check` | Boot-time health audit |
| `check` | Quick system audit |
| `diagnose` | Full diagnosis |
| `plan` | Generate a repair plan without executing it |
| `repair` | Diagnose, plan, confirm, then execute |
| `plasma-recovery` | KDE crash explanation and confirmed package repair |
| `snapshot` | Create, list and delete snapshots |
| `log` | Show log directory or latest log |

</details>

<details>
<summary><b>🧩 Core modules</b></summary>

| Module | Responsibility |
|---|---|
| `cli.py` | Entry point for the recovery engine |
| `state.py` | Coordinates collectors and builds the unified state |
| `schema.py` | Pydantic data models |
| `collectors/` | `boot`, `initramfs`, `storage`, `packages`, `kernel` |
| `checker.py` | Compares live state to a snapshot or expected values |
| `diagnosis.py` | Turns differences into context-aware findings |
| `planner.py` | Builds an ordered, dependency-expanded repair plan |
| `repair.py` | Executes plan steps and logs results |
| `snapshot.py` | Creates, loads, lists, prunes snapshots |
| `logger.py` | File and console logging with safe fallback |
| `reporter.py` | Terminal and structured reports |
| `plasma_watch.py` | KDE Plasma crash monitoring |

A failed collector is marked as a collection failure, not as valid empty data, and the checker skips those sections to avoid false findings.

</details>

<details>
<summary><b>📁 Installation layout & services</b></summary>

| Location | Purpose |
|---|---|
| `/usr/lib/nexis/nexis-core/` | Installed recovery engine |
| `EFI/nexis-core/` | Engine copy on the EFI filesystem |
| `/usr/lib/nexis/recovery-install.json` | Install manifest |
| `/var/log/nexis-recovery/` | Logs |
| `/var/lib/nexis-recovery/` | State |
| `/var/lib/nexis-recovery/snapshots/` | Snapshots |

Services: `nexis-recovery`, `nexis-recovery-tty`, `nexis-recovery-boot-failure`, `nexis-plasma-watch`, `nexis-plasma-recovery`.

Installation uses staged `.new-*` and `.old-*` paths with a journal, so failures can be cleaned up or rolled back where possible. Uninstalling removes only NEXIS components, never the EFI partition, partition layout or system bootloader.

</details>

<details>
<summary><b>✅ Install prerequisites checked</b></summary>

- Python 3.11+ and Pydantic 2+
- `pacman`
- Core utilities such as `systemctl`, `systemd-run`, `findmnt`, `lsblk`, `mount`, `mkinitcpio`, `journalctl`, `loginctl`, `pgrep`
- Active bootloader, EFI partition, kernel and initramfs files, root filesystem, and free space on the EFI filesystem

Installation pauses if a blocking prerequisite is missing.

</details>

## 🧭 Compatibility

| Area | Current implementation |
|---|---|
| Primary distribution | CachyOS |
| Package ecosystem | Arch Linux (`pacman`, `yay`) |
| GPUs detected | NVIDIA, AMD, Intel |
| GPU driver setup | CachyOS `chwd` profiles only |
| Recovery bootloaders | Limine, GRUB, systemd-boot |
| Crash monitoring | KDE Plasma only |
| Main GUI | GTK4 + libadwaita |
| Display tearing fix | X11 (`picom`) |
| Package backups | Explicitly installed package lists |

> [!WARNING]
> Driver changes can prevent the graphical environment from starting. On non-CachyOS systems, use your distribution's official driver method. The NEXIS driver workflow refuses to run there.

**NEXIS does not currently claim:**

- Compatibility with every Linux distribution
- GPU driver installation outside CachyOS
- Crash monitoring for GNOME, XFCE or other desktops
- Full disk-image or personal-file backups
- Automatic rollback of every change (undo is per-operation)
- That every Windows app or game will run
- A universal Wayland display fix

## 🧰 Tech stack

| | |
|---|---|
| **Language** | Python 3, Pydantic 2 |
| **UI** | GTK4, libadwaita, PyGObject, GLib |
| **System** | systemd, `systemd-run`, `mkinitcpio`, `efibootmgr`, `findmnt`, `lsblk`, `lspci`, `rfkill`, `journalctl`, `loginctl` |
| **Packages** | `pacman`, `yay` |
| **Audio** | PipeWire, WirePlumber |
| **Packaging** | ZIP archive embedded as Base64 |

## 📐 Design principles

- **Separation of responsibilities:** the GUI and recovery engine are independent.
- **Explicit repair:** diagnose, plan, confirm, then execute.
- **Risk-aware:** anything that can affect bootability is handled as high risk.
- **Conservative inspection:** missing data is never treated as a real configuration.
- **Bootloader-aware:** targets the existing bootloader and preserves the EFI partition.
- **Observable:** command output, progress, history and results are visible.

## 📦 Repository structure

```text
NEXIS_toolkit/
├── Nexis.py          # desktop app with embedded nexis-core archive
└── README.md
```

---

<div align="center">

**NEXIS** makes Linux maintenance more accessible without taking away your ability to inspect and control what it does.

</div>
