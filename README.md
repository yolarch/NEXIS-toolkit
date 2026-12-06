<div align="center">

# 🛡️ NEXIS

**CachyOS & Arch Linux system management, diagnostics, repair and recovery toolkit**

NEXIS combines a GTK4 desktop application with an independent Python recovery engine. It provides package and application management, GPU driver setup, system repair workflows, integrity checks, diagnostics, snapshots, and a text-based Recovery path that uses the system's existing kernel, root filesystem, and bootloader.

![Status](https://img.shields.io/badge/status-stable%201-success?style=for-the-badge)
![Version](https://img.shields.io/badge/source-v9.5.0-blue?style=for-the-badge)
![Python](https://img.shields.io/badge/python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![GTK4](https://img.shields.io/badge/GTK4-libadwaita-4A86CF?style=for-the-badge&logo=gtk&logoColor=white)
![Arch](https://img.shields.io/badge/Arch-CachyOS-1793D1?style=for-the-badge&logo=archlinux&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-green?style=for-the-badge)

[Quick start](#-quick-start) · [Features](#-features) · [Architecture](#-architecture) · [Recovery](#-recovery-system) · [Diagnostics](#-diagnostics-and-integrity) · [Compatibility](#-compatibility) · [FAQ](#-faq)

</div>

---

> [!NOTE]
> **NEXIS Stable 1.** This release has passed the maintainer's direct acceptance testing on the target system. The automated regression suite also covers the application, embedded Core, archive validation, command interfaces, diagnostics, snapshots and recovery logic. Stable 1 describes the tested release state; it does not imply compatibility with every Linux distribution, firmware, filesystem or hardware configuration.

> [!CAUTION]
> **NEXIS Recovery is not a standalone rescue operating system.** Its boot entry starts the Linux kernel and root filesystem already installed on the machine. It cannot start if the selected bootloader, kernel, or root filesystem is unavailable. Do not treat it as the only recovery method.

> [!NOTE]
> This document describes **NEXIS v9.5.0 — Stable 1** and the embedded **Nexis Core 0.1.0** payload. Compatibility metadata coordinates application, Core, snapshot-schema, and Recovery-payload versions.

## 💡 What is NEXIS?

NEXIS is a Linux system-management and recovery toolkit built around two cooperating components:

- **NEXIS Desktop Application:** a GTK4/libadwaita interface for application and package management, drivers, system fixes, services, diagnostics, integrity checks, and Recovery installation.
- **Nexis Core:** an independent Python package with its own CLI. It collects system state, evaluates evidence, diagnoses problems, builds repair plans, executes confirmed operations, manages snapshots, and generates reports.

The Core does not depend on the GTK interface. It can run from the installed system Core path or from the Recovery session, which is important when the desktop itself is unavailable.

NEXIS does not treat a detected problem as permission to modify the machine. The repair workflow separates collection, diagnosis, planning, preflight validation, confirmation, execution, and reporting.

## 🚀 Quick start

### Requirements

- Python 3.11 or newer
- GTK4
- libadwaita
- PyGObject
- Pydantic 2 or newer
- `pacman`
- `yay` for AUR operations (NEXIS includes a bootstrap workflow)
- `git` for retrieving the application and bootstrapping AUR build tools

### Install dependencies on Arch Linux / CachyOS

```bash
sudo pacman -S --needed \
  python python-gobject gtk4 libadwaita \
  python-pydantic git
```

### Get and run NEXIS

```bash
git clone https://github.com/yolarch/NEXIS_toolkit.git
cd NEXIS_toolkit
python Nexis.py
```

The desktop application does not require Recovery to be installed. Recovery is an optional subsystem that you install from the **Recovery System** page inside NEXIS.

### AUR support

AUR actions require `yay`. If it is not available, NEXIS offers a bootstrap flow. The bootstrap uses a unique user-owned temporary build directory, validates the checkout and configured remote, and invokes `makepkg` as the non-root user. It does not use a shared fixed build directory.

## ✨ Features

<table>
<tr>
<td width="33%" valign="top">

### 📦 Apps & packages

- Categorized application catalog
- Search, install, reinstall, update and removal
- Batch installation
- Pacman and AUR package-list backup/restore
- Package operation history and supported undo actions

</td>
<td width="33%" valign="top">

### 🎮 Gaming

- Steam and Discord
- Lutris and Heroic
- Wine and Proton tools
- ProtonUp-Qt
- SteamTinkerLaunch
- MangoHud and GameMode

</td>
<td width="33%" valign="top">

### 🪟 Windows applications

- Wine + Winetricks
- ProtonGE
- Bottles
- PlayOnLinux

</td>
</tr>
<tr>
<td width="33%" valign="top">

### 🖥️ GPU drivers

- NVIDIA, AMD and Intel GPU detection
- CachyOS `chwd` hardware profiles
- Vendor-specific driver/profile selection
- Driver workflow restricted to supported CachyOS profiles

</td>
<td width="33%" valign="top">

### 🔧 System repair

- Wi-Fi and Bluetooth
- PipeWire/PulseAudio sound recovery
- Initramfs regeneration
- Time synchronization and printing
- Cache and package cleanup
- Display and NVIDIA-related actions

</td>
<td width="33%" valign="top">

### ⚡ Power & services

- Sleep and screen timeout
- TLP and auto-cpufreq setup
- GameMode setup
- systemd service status and toggling
- NetworkManager, Bluetooth, CUPS, SSH and Reflector

</td>
</tr>
<tr>
<td width="33%" valign="top">

### 🩺 Diagnostics

- System and hardware inventory
- Package and service state
- Network interface information
- Journal errors and collection status
- Markdown, text and HTML exports
- Optional private-identifier redaction

</td>
<td width="33%" valign="top">

### 🩹 Integrity scan

- Checks package-owned files with `pacman -Qkk`
- Separates missing and modified files
- Allows selection of repair targets
- Adds extra confirmation for critical system packages

</td>
<td width="33%" valign="top">

### ↩️ Operations & history

- Operation tracking and progress
- Cancellation for supported operations
- Command history and task feedback
- Undo for operations that register a reversible action
- Serialized mutation workflows

</td>
</tr>
</table>

Also included: global search across applications, fixes and drivers; an integrated terminal; sudo authentication through an Askpass flow; and a Recovery management page.

### Application catalog

The catalog is grouped into the following categories. Package availability depends on enabled repositories and AUR access.

| Category | Applications |
|---|---|
| Gaming | Discord, Steam |
| Entertainment | Spotify, VLC, Kodi, Stremio |
| Productivity & creative | VS Code, Obsidian, LibreOffice, GIMP, Inkscape, Blender |
| Browsers | Firefox, Brave, Chromium, Vivaldi, Opera |
| Tools | Timeshift, GParted, HardInfo, Neofetch, Stacer, Flatpak, htop, btop, OpenRGB, EasyEffects |
| Communication | Telegram, Signal, Slack, Zoom, Element |
| Development | Docker, Node.js, Python, Rust, Go, PostgreSQL, MySQL/MariaDB, Redis, Jenkins |
| Media | Kdenlive, OBS Studio, Audacity, HandBrake, MKVToolNix |

### Gaming tools

NEXIS provides installation actions for Lutris, Heroic Games Launcher, Wine, ProtonUp-Qt, SteamTinkerLaunch, MangoHud, and GameMode.

### System fixes

| Fix | Behavior |
|---|---|
| Bluetooth | Enables/restarts the Bluetooth service, unblocks Bluetooth through `rfkill`, and provides an advanced hardware/module diagnostic path. |
| Wi-Fi | Restarts NetworkManager, unblocks Wi-Fi through `rfkill`, and provides an advanced diagnostic and network-scan path. |
| No sound | Installs the relevant PipeWire packages, attempts a PipeWire service restart, and uses a separate PulseAudio fallback if needed. |
| Advanced audio | Contains buffer, power-saving, firmware and XRUN-related steps. The ASUS-specific IRQ operation remains gated because its safe structured executor is not implemented. |
| Boot Issues | Runs `mkinitcpio -P` to rebuild all configured presets. This is a broad GUI action; Nexis Core uses target-kernel evidence for its Recovery repair path. |
| Wrong clock | Enables NTP synchronization through `systemd-timesyncd`. |
| Printer | Installs CUPS components and enables the printing service. |
| NVIDIA DRM modeset | Edits the GRUB configuration path to add `nvidia_drm.modeset=1`; creates and validates a backup and restores it if the configuration operation fails. |
| Screen tearing | Installs picom and writes a VSync configuration. **X11 only.** |
| Maximum refresh rate | Queries connected displays and supported modes through `xrandr`, then applies a selected highest supported refresh rate. |
| Secure Boot warning | Checks Secure Boot status with `mokutil` and displays NVIDIA DKMS guidance. This is diagnostic; it does not sign a driver. |
| Advanced cleanup | Reviews orphan packages and exact cleanup targets, then asks for confirmation before removing package/cache/journal/thumbnail data. |
| TLP | Installs TLP and its related package, then attempts setup. |
| auto-cpufreq | Installs and invokes the auto-cpufreq setup workflow. |

Some advanced or hardware-specific actions remain intentionally unavailable until their target selection, configuration backup, and structured execution paths are complete. An unavailable action reports that it did not make a system change.

### Managed services

| Service | systemd unit | Purpose |
|---|---|---|
| NetworkManager | `NetworkManager` | Network connectivity |
| Bluetooth | `bluetooth` | Bluetooth devices |
| CUPS | `cups` | Printing |
| SSH Daemon | `sshd` | Remote SSH access |
| Reflector | `reflector` | Mirror-list updates |

## 🩺 Diagnostics and integrity

### System diagnostics

The Diagnostics page collects information across several areas:

- **System:** distribution/OS, kernel, architecture, hostname and uptime
- **Hardware:** CPU, core count, memory, GPU, GPU driver and disk usage
- **Software:** installed package count, Yay version and active services
- **Network:** network interfaces
- **Issues:** failed services and recent journal errors
- **Collection status:** which sections were collected and which commands failed

Diagnostic command results use structured fields for success, stdout, stderr, return code, timeout state and error category. A failed command is not treated as a valid empty result.

Reports can be exported as Markdown (`.md`), plain text (`.txt`) or HTML (`.html`).

### Private-identifier redaction

The export dialog includes **Redact private identifiers**. When enabled, NEXIS redacts known hostnames, the current username, machine IDs, MAC addresses, and private, loopback or link-local IP addresses in the exported copy.

Redaction operates on a deep copy. It does not modify the in-memory diagnostic state used by the application.

### System File Integrity Scan

The integrity scanner uses Pacman package verification (`pacman -Qkk`) to identify package-owned files that are missing or differ from their packaged versions.

The report separates:

- **Missing files**
- **Modified files**

You select the package/file targets to repair. Modified files require an additional confirmation, and critical packages such as the kernel, `glibc`, `systemd` and `pacman` receive an extra confirmation step before reinstall.

This is package-file verification, not a general-purpose filesystem malware scanner. It evaluates the files and metadata reported by Pacman.

## 🧠 Architecture

NEXIS separates the desktop interface from the recovery engine.

<table>
<tr>
<td width="50%" valign="top">

### 🖼️ Desktop application

**GTK4 + libadwaita + PyGObject**

- Builds the desktop interface and application catalog
- Runs package, driver and system-management actions
- Handles sudo authentication through Askpass
- Runs background work and command processes
- Tracks managed operations and their state
- Installs, checks and uninstalls the Recovery subsystem
- Embeds the Nexis Core ZIP payload

</td>
<td width="50%" valign="top">

### 🧩 Nexis Core

**Independent Python package and CLI**

- Collects system state
- Validates collection results and baselines
- Compares current state with expected/snapshot state
- Produces evidence-backed findings
- Builds dependency-aware repair plans
- Runs preflight checks and confirmed repairs
- Manages state snapshots and retention
- Generates terminal and structured reports
- Provides KDE Plasma crash-monitoring support

</td>
</tr>
</table>

### Embedded Core payload

The desktop application embeds Nexis Core as a Base64-encoded ZIP archive. The application validates the archive before using it. Validation rejects unsafe member paths, absolute paths, symlinks, duplicate entries, unexpected archive roots and excessive member sizes.

During Recovery installation, the validated Core payload is extracted into a staging location and deployed to the system and existing EFI filesystem. The Core can also be built as a Python wheel using its `pyproject.toml`.

### Core modules

| Module | Responsibility |
|---|---|
| `cli.py` | Core command-line entry point and command routing |
| `state.py` | Coordinates collectors and builds the unified system state |
| `schema.py` | Pydantic data models and state/finding schemas |
| `collectors/` | Distribution, architecture, storage, fstab, kernel, initramfs, bootloader and package collection |
| `checker.py` | Compares live state with a compatible snapshot or expected values |
| `diagnosis.py` | Converts evidence-backed differences into findings |
| `planner.py` | Expands dependencies and orders repair steps |
| `repair.py` | Performs preflight checks and executes confirmed repair plans |
| `snapshot.py` | Creates, loads, lists, protects and prunes snapshots |
| `logger.py` | Private log files, rotation and console fallback |
| `reporter.py` | Terminal and structured diagnostic/repair reports |
| `plasma_watch.py` | Monitors active KDE Plasma sessions and requests the Recovery service |
| `compatibility.py` | Validates application/Core/schema/Recovery version compatibility |

### Repair pipeline

```mermaid
flowchart TD
    A[Target Linux system] --> B[State collectors]
    B --> C[Collection validation]
    C --> D[Checker and baseline comparison]
    D --> E[Diagnoser]
    E --> F[Dependency-aware Planner]
    F --> G[Operation-specific preflight]
    G --> H{User confirmation}
    H -->|Skip| X[No repair executed]
    H -->|Confirm| I[Protected pre-repair snapshot]
    I --> J[Executor]
    J --> K[Reporter and operation results]
```

The pipeline distinguishes collection failure from valid empty state. If a collector fails, the affected section is marked as incomplete rather than being interpreted as healthy or missing.

The planner expands dependencies and orders the available steps. The executor checks dependencies again at execution time. If a prerequisite fails or is skipped, dependent steps are skipped with a recorded reason, while independent work can continue when safe.

Findings include evidence, severity, confidence, risk, recommended action, collection status and automated/manual classification. Incomplete collection is not reported as a healthy system.

## ⛑️ Recovery System

### What Recovery is — and what it is not

NEXIS Recovery is a text-based repair session integrated with the machine's existing Linux installation. The native bootloader entry starts the selected installed kernel and root filesystem, then activates the Nexis repair service on TTY1.

It is **not** a separate live Linux distribution or a replacement kernel environment. It cannot start if the selected bootloader, kernel or root filesystem is completely unavailable.

NEXIS does not create, resize, format or repartition disks. It does not install a second bootloader. It uses the existing mounted EFI System Partition and adds one Recovery entry to the detected active bootloader.

### Supported bootloaders

- Limine
- GRUB
- systemd-boot

NEXIS detects the active bootloader from available firmware, configuration and system evidence. Residual files alone do not establish which bootloader is active. If the active loader or required target cannot be identified reliably, installation or a loader-specific operation can stop for review.

### Recovery installation

The installer performs prerequisite checks before changing the system. Checks include:

- Required privileges and target distribution
- Python and Pydantic availability
- Required system commands
- Root filesystem and mount state
- Kernel and initramfs evidence
- Active bootloader and, where applicable, architecture
- Existing EFI mount and FAT filesystem type
- EFI writeability, destination path and available space
- Package-manager lock state and required commands

Blocking conditions stop installation until they are resolved. The installer does not create or format an EFI partition.

The Recovery payload is staged before deployment. The installer uses transaction-specific paths, an exclusive installation lock, a journal, file/content validation and rollback handling. It checks the existing destination before replacing it and limits cleanup to paths owned by the current transaction. The installer tracks replacement state for both the system Core and the local Core, restores the previous Core when a later installation step fails, and validates destination path types before replacement or rollback. Directory symlinks, broken symlinks and regular files are rejected where a real directory is required. If a previous installation was interrupted and its state cannot be established safely, the installer stops for review rather than blindly continuing.

### Installation status is not boot verification

The installer reports separate states for installation, EFI filesystem validation, kernel and initramfs validation, boot-entry registration, boot-entry discoverability, and Recovery boot verification. Installation success and boot verification remain distinct states: the installer does not mark a Recovery entry as boot-tested merely because its files and boot entry are installed.

### Recovery boot health check

A one-shot systemd service runs a quiet health check after `multi-user.target`, with a short timeout. It runs as `nobody`. Healthy boots do not open the Recovery interface.

If the check returns a critical finding in the monitored boot-related sections, systemd starts the Recovery failure service, which opens the text repair flow on TTY1. The health-check service is non-boot-critical and is designed not to hold up the graphical login indefinitely.

### KDE Plasma crash recovery

A separate systemd service monitors active KDE Plasma sessions. It checks the presence of `plasmashell` and KWin, applies startup/crash grace periods, and records a crash marker when a persistent failure is detected.

The monitor does not itself restart or repair the desktop. It requests the Nexis Plasma Recovery service, which switches to a text repair session on TTY1 and presents recent relevant system information.

The recovery flow offers a recover-or-skip choice. If you confirm, it can reinstall the KDE Plasma workspace and KWin packages. This does not reset the home directory or Plasma settings, and it cannot guarantee a fix for GPU drivers, display configuration, storage problems or user-level configuration issues. Save work before entering the TTY recovery flow because switching away from the graphical session can lose unsaved changes.

**Desktop monitoring is KDE Plasma only.** GNOME, XFCE and other desktop environments are not monitored.

### Kernel and initramfs repair

Nexis Core uses a kernel inventory rather than guessing from filenames or modification times. It distinguishes the running kernel from installed kernel packages and associates candidate kernels with their initramfs images and bootloader references.

The repair path receives explicit target-kernel and initramfs evidence from the target system. It does not infer the target from the Recovery environment's `uname` output.

- Kernel reinstall targets a uniquely selected installed kernel and its owning package, and performs an actual reinstall even when the package is already installed.
- Initramfs repair checks the matching kernel, preset assignments, generated images and bootloader references.
- Previous initramfs images are backed up and restored if the rebuild or verification fails.
- Bootloader selection follows the active bootloader configuration rather than treating leftover files from another loader as proof that it is active. Ambiguous kernel/image/bootloader evidence blocks the automatic action.
- EAC kernels are not automatically reinstalled or rebuilt by Nexis. Other independent repairs can remain available.

The desktop **Boot Issues** action is intentionally broader: it runs `mkinitcpio -P` to rebuild all configured presets. The Core Recovery path is target-aware and uses the selected kernel evidence.

### Recovery CLI

The Core provides the following commands:

| Command | Purpose |
|---|---|
| `nexis-core check` | Collects system state and runs a system audit |
| `nexis-core boot-check` | Runs the boot-health audit |
| `nexis-core diagnose` | Produces a detailed findings report |
| `nexis-core plan` | Builds and displays a repair plan without executing it |
| `nexis-core repair` | Diagnoses, plans, requests confirmation and executes eligible repairs |
| `nexis-core snapshot take` | Saves a system-state snapshot |
| `nexis-core snapshot list` | Lists saved snapshots |
| `nexis-core snapshot delete ID` | Deletes a snapshot by ID |
| `nexis-core plasma-recovery` | Runs the KDE Plasma crash-recovery flow |
| `nexis-core log show` | Displays the latest Core log location |

The installed Python module can also be invoked with:

```bash
python -m nexis.cli --help
```

Repair commands can modify the target system and may require administrator privileges. Review the diagnosis, plan and confirmation prompts before continuing.

### Recovery installation paths

| Path | Purpose |
|---|---|
| `/usr/lib/nexis/nexis-core/` | System-installed Core used by the application and Recovery |
| `/usr/lib/nexis/venv/` | Root-owned Python virtual environment used when the required Python dependency is not available through the system package path |
| `/usr/lib/nexis/recovery-install.json` | Recovery installation manifest |
| `EFI/nexis/nexis-core/` | Recovery Core copy on the existing EFI filesystem, relative to the mounted EFI partition |
| `/var/lib/nexis-recovery/install-journal.json` | Recovery installation transaction journal |
| `/var/lib/nexis-recovery/snapshots/` | Recovery system-state snapshots |
| `/var/log/nexis-recovery/` | Recovery logs |

Recovery installs these systemd units:

- `nexis-recovery.service`
- `nexis-recovery-tty.service`
- `nexis-recovery-boot-failure.service`
- `nexis-plasma-watch.service`
- `nexis-plasma-recovery.service`

### Recovery uninstall vs. NEXIS uninstall

These are separate operations:

- **Uninstall Recovery** removes the Recovery-owned systemd units, its bootloader entry, its EFI Recovery payload and its installation manifest. It does not uninstall the main NEXIS desktop application or remove the shared system Core used by that application.
- **Uninstall NEXIS** removes the main application and its installed components. If Recovery is installed, the self-uninstall workflow also removes its Recovery entry, EFI payload and services.

Before Recovery-owned files are removed, the uninstall workflow revalidates the EFI mount, FAT filesystem, writeability and target path. If the target is no longer safe, it aborts before deleting Recovery files. Neither operation formats the EFI partition, changes the partition layout or uninstalls the machine's bootloader. Recovery uninstall retains Recovery logs and snapshots rather than assuming those directories were created exclusively by the current installation. The shared `/usr/lib/nexis/` Core is preserved by Recovery-only uninstall; full NEXIS self-uninstall is a separate operation.

## 📸 Snapshots and backups

Nexis Core snapshots are structured, versioned JSON records of system state. They can capture information used for comparison and diagnosis, such as storage, kernel, bootloader, initramfs and package state.

A Core snapshot is **not**:

- A disk image
- A Btrfs/ZFS filesystem snapshot
- A backup of personal files
- A complete rollback of arbitrary system changes

Snapshot storage uses restrictive directory/file permissions, validated IDs and metadata, and atomic writes through a same-directory temporary file. Retention protects snapshots associated with active repair operations and the newest known-good boot snapshot; retention can exceed the configured count when protected snapshots or deletion failures require it.

The Packages page separately saves explicitly installed Pacman and AUR package lists. These lists store package names, not package archives or configuration files. Restore requires the corresponding repositories/AUR packages to remain available.

NEXIS can also use Timeshift before selected critical operations when Timeshift is installed. This is an optional separate backup path; it is not the same as a Nexis Core state snapshot.

## ⚙️ Command execution and operation lifecycle

NEXIS distinguishes user-entered terminal commands from application-managed actions.

- The integrated Terminal accepts user-entered interactive shell commands.
- Managed package, repair and system operations use validated arguments and structured command execution paths where implemented.
- Managed package workflows use validated package identifiers and Pacman `--` delimiters on the structured execution paths. Some legacy package routes retain their own execution flow and are not covered by a blanket claim that every call site uses the same command interface.
- Command results preserve success, stdout, stderr, return code, timeout and error category.
- Failed diagnostic commands do not become false “missing package” or “healthy” results.

The `OperationManager` tracks registered operations, their IDs, types, start/finish state, cancellation requests, active processes and lock ownership. Mutating operations are serialized where required; independent read-only operations can overlap. Tracking guarantees apply to registered operations; legacy workers outside that registry are not represented as managed operations.

PTY command runners track worker threads, child processes, process groups and file descriptors. Supported cancellation sends SIGTERM and escalates when necessary. Package transactions and Recovery installation are protected from force-stop cancellation. Window shutdown waits for registered work rather than silently abandoning tracked operations.

The manager does not claim ownership of arbitrary user-entered terminal commands or workers that do not register with it. Supported operation cancellation and shutdown behavior applies to the registered lifecycle paths.

### Managed command execution

Application-managed package, repair and system actions use structured argument arrays rather than passing internal command strings to an interactive shell. The GUI distinguishes its user-facing terminal from managed operations. Package identifiers are validated on supported package workflows, Pacman targets use `--` delimiters, and sequential command groups stop when a required command fails. Actions that do not yet have a reviewed structured implementation remain gated instead of falling back to shell execution.

The operation lifecycle tracks registered work, child processes and PTY resources. Supported cancellation targets the process group, escalates when required, and protects package transactions and Recovery installation from force-stop cancellation.

### Sudo Askpass

Privileged operations use the NEXIS Askpass flow. Its local socket protocol uses bounded JSON frames, request IDs, response validation, timeouts and disconnect handling. The generated helper checks the matching request and success status. Passwords are not placed in command arguments or written to ordinary files.

## 🔐 Compatibility

| Area | Current implementation |
|---|---|
| Primary targets | CachyOS and Arch Linux |
| Package ecosystem | Pacman; Yay for AUR workflows |
| Main GUI | GTK4 + libadwaita + PyGObject |
| Python | 3.11+ |
| Core data models | Pydantic 2+ |
| GPU detection | NVIDIA, AMD and Intel |
| GPU driver profiles | CachyOS `chwd` profiles |
| Recovery bootloaders | Limine, GRUB, systemd-boot |
| Desktop crash monitor | KDE Plasma only |
| Screen-tearing action | X11 / picom |
| Refresh-rate action | X11 / xrandr |
| Package backups | Explicitly installed Pacman and AUR package lists |

> [!WARNING]
> GPU driver changes can prevent the graphical environment from starting. NEXIS driver setup uses CachyOS `chwd` profiles and refuses to run its driver workflow on other distributions. On other Arch-derived systems, use the distribution's supported driver-management method.

### Known compatibility limits

NEXIS does not currently claim:

- Compatibility with every Linux distribution or every Arch derivative
- GPU driver installation outside the supported CachyOS `chwd` workflow
- Crash monitoring for GNOME, XFCE or other desktop environments
- A standalone Recovery operating system independent of the installed kernel/root filesystem
- Full disk-image or personal-file backups
- Automatic rollback of every system change
- That every Windows application or game runs through Wine/Proton
- A universal Wayland display or screen-tearing fix
- Successful Recovery boot on every firmware, filesystem and bootloader configuration

## 🧪 Verification and test coverage

NEXIS **Stable 1** is the maintainer-accepted release after direct testing on the target machine. The v9.5.0 remediation run also records the following automated checks on **2026-12-06**:

| Validation | Result |
|---|---|
| Application test discovery | 142 tests passed |
| Embedded Nexis Core unit suite | 16 tests passed |
| Embedded Core archive validation suite | 5 tests passed |
| Python syntax compilation | Passed |
| Core wheel build | Passed |
| Core wheel install into a temporary target | Passed |
| Installed Core import | Passed |
| Core CLI help invocation | Passed |

The automated tests cover targeted behavior including kernel/initramfs inventory, bootloader detection, storage mapping, fstab parsing, baseline validation, collection errors, package-query states, Pacman repair policy, target-kernel handoff, mocked initramfs repair, repair preflight, snapshot atomicity/permissions/IDs/pruning, logger permissions/rotation, command-interface contracts, operation management, Askpass framing, diagnostic command results, export redaction, and embedded archive validation.

The automated suite is complemented by maintainer acceptance testing on the target system. The test counts above describe automated regression coverage; they are not presented as a substitute for the direct system testing used to accept Stable 1. Hardware, firmware, filesystem and distribution combinations outside the tested target remain configuration-dependent. Recovery also retains its architectural dependency on the installed kernel, root filesystem and active bootloader, as described above.

## ❓ FAQ

<details>
<summary><b>Does NEXIS require Recovery to use the desktop application?</b></summary>

No. The GTK application runs independently. Recovery is an optional subsystem installed from the Recovery System page.

</details>

<details>
<summary><b>Can Recovery boot if my installed kernel is broken?</b></summary>

Not necessarily. Recovery starts the installed kernel and root filesystem. If that kernel cannot start, or the root filesystem/bootloader is unavailable, this Recovery path cannot start either. Keep a live USB available.

</details>

<details>
<summary><b>Does Recovery install another kernel or bootloader?</b></summary>

No. It selects an existing installed kernel and adds one Recovery entry to the detected active bootloader. It does not install a second bootloader or create/format an EFI partition.

</details>

<details>
<summary><b>Does NEXIS automatically repair an EAC kernel?</b></summary>

No. Nexis Core does not automatically reinstall or rebuild an EAC kernel. It leaves that kernel unchanged and can continue offering independent repairs when they are safe.

</details>

<details>
<summary><b>Does a snapshot restore my files if a repair fails?</b></summary>

No. A Nexis Core snapshot is a JSON record of system state used for comparison and diagnosis. It is not a filesystem snapshot or a general rollback. Some individual repair and installation operations have their own operation-specific backup/restore handling.

</details>

<details>
<summary><b>Can NEXIS repair missing or modified system files?</b></summary>

The System File Integrity Scan checks package-owned files with `pacman -Qkk`. You can select reported targets for repair. Modified files and critical system packages require explicit confirmation before reinstall.

</details>

<details>
<summary><b>Can NEXIS fix a KDE Plasma crash?</b></summary>

The KDE Plasma monitor detects persistent `plasmashell` or KWin process failures and opens a text recovery flow on TTY1. After confirmation, it can reinstall the Plasma workspace and KWin packages. It does not reset user settings and cannot guarantee a fix for driver, display, storage or user-configuration problems.

</details>

<details>
<summary><b>Does the Plasma monitor work with GNOME or XFCE?</b></summary>

No. The current crash monitor is KDE Plasma-specific.

</details>

<details>
<summary><b>Does NEXIS work outside CachyOS?</b></summary>

The primary targets are CachyOS and Arch Linux. Pacman-based functionality can apply to other Arch-derived systems, but that does not certify every feature. GPU driver setup depends on CachyOS `chwd` profiles and refuses to run on other distributions.

</details>

<details>
<summary><b>Which bootloaders does Recovery support?</b></summary>

Limine, GRUB and systemd-boot. NEXIS detects the active loader and adds its Recovery entry there. It does not install an unrelated bootloader.

</details>

<details>
<summary><b>Does uninstalling Recovery uninstall NEXIS?</b></summary>

No. Recovery uninstall removes the Recovery subsystem and its boot entry. It leaves the main desktop application and shared system Core in place. Full NEXIS self-uninstall is a separate operation.

</details>

<details>
<summary><b>Does NEXIS run continuously in the background?</b></summary>

The desktop application runs when opened. Recovery includes a one-shot boot health check and, when installed, a persistent KDE Plasma session monitor. The Plasma monitor is not installed as a universal desktop monitor.

</details>

## 🤝 Contributing and support

Issues, reproducible bug reports and contributions are welcome.

When reporting a problem, include:

- NEXIS application and Core versions
- Distribution and version
- Kernel package and running kernel
- Bootloader and EFI mount point
- Desktop environment and session type (Wayland/X11)
- Relevant command output
- A NEXIS Diagnostics export, with private-identifier redaction enabled when sharing it publicly

Do not include passwords, authentication tokens or other secrets in bug reports.

## 🧰 Technology stack

| Area | Technologies |
|---|---|
| Language | Python 3 |
| GUI | GTK4, libadwaita, PyGObject, GLib |
| Data models | Pydantic 2 |
| System integration | systemd, `systemd-run`, `mkinitcpio`, `efibootmgr`, `findmnt`, `lsblk`, `lspci`, `rfkill`, `journalctl`, `loginctl` |
| Package management | `pacman`, `yay`, `makepkg` |
| GPU profiles | CachyOS `chwd` |
| Audio | PipeWire, WirePlumber, PulseAudio fallback |
| Display tools | `xrandr`, picom, `mokutil` |
| Core packaging | `setuptools`, wheel |
| Embedded payload | Validated ZIP archive encoded as Base64 |

## 🧭 Design principles

- **Separation of responsibilities:** the GUI and Nexis Core remain independent components.
- **Evidence before action:** collection and diagnosis precede planning and execution.
- **Explicit repair:** a finding does not authorize a change; repair requires confirmation.
- **Dependency-aware execution:** failed prerequisites block dependent steps without automatically suppressing unrelated safe work.
- **Risk-aware handling:** boot-critical and destructive operations receive operation-specific checks and confirmations.
- **Conservative detection:** unknown or incomplete evidence is not converted into a guessed configuration.
- **Transaction-aware installation:** Recovery uses a lock, journal, staged paths, validation and rollback handling.
- **Observable behavior:** command output, operation state, progress, history and structured findings remain available.
- **Compatibility-aware data:** application, Core, snapshot schema and Recovery payload versions are checked explicitly.

## 📦 Repository and embedded Core layout

The desktop application entry point is `Nexis.py`. The Nexis Core source package is embedded in the application as a ZIP payload and contains the following principal modules:

```text
nexis-core/
├── README.md
├── pyproject.toml
├── nexis/
│   ├── __init__.py
│   ├── checker.py
│   ├── cli.py
│   ├── collectors/
│   │   ├── boot.py
│   │   ├── initramfs.py
│   │   ├── kernel.py
│   │   ├── packages.py
│   │   └── storage.py
│   ├── compatibility.json
│   ├── compatibility.py
│   ├── diagnosis.py
│   ├── logger.py
│   ├── planner.py
│   ├── plasma_watch.py
│   ├── repair.py
│   ├── reporter.py
│   ├── schema.py
│   ├── snapshot.py
│   └── state.py
└── tests/
    ├── test_checker.py
    ├── test_collector_parsing.py
    ├── test_planner.py
    ├── test_repair_executor.py
    ├── test_reporter_collection_status.py
    └── test_snapshot_manager.py
```

The application repository also contains regression tests for the outer embedded archive and application-level interfaces. The embedded Core tests and application tests cover different layers.

---

<div align="center">

**NEXIS Stable 1** — Linux system management, evidence-based repair planning, and an integrated Recovery path.

[GitHub Repository](https://github.com/yolarch/NEXIS_toolkit)

</div>
