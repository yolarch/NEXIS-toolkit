# Nexis (coming Soon)


# this is the beta 1 from nexis 
NEXIS — Linux System Management, Diagnostics & Recovery Toolkit

<p align="center">
  <strong>A modular Linux system management and recovery platform</strong>
  <br>
  GTK4 · libadwaita · Python · CachyOS / Arch Linux ecosystem
</p>

⸻

1. Project Overview

NEXIS is a Linux system management, diagnostics, maintenance, and recovery toolkit. It combines a graphical desktop application with an independent recovery engine designed to inspect system state, identify critical problems, construct repair plans, and execute confirmed recovery operations.

The project is designed around a simple objective:

Provide a unified interface for managing, diagnosing, maintaining, and recovering a Linux system without requiring users to manually execute every administrative operation.

NEXIS brings several system-management capabilities into one application:

* Application and package management.
* Gaming software and Windows compatibility tooling.
* GPU detection and driver configuration.
* Display and desktop troubleshooting.
* Network, audio, power, and system fixes.
* System service management.
* Package backup and restoration.
* System diagnostics and report generation.
* Operation history and undo support.
* A dedicated recovery engine.
* Boot-time system health checks.
* KDE Plasma crash detection and recovery.
* System-state snapshots and comparison.
* Automated diagnosis and dependency-aware repair planning.

NEXIS is not simply a graphical frontend for package installation. Its recovery subsystem has its own CLI, state-collection modules, diagnostic logic, repair planner, execution engine, snapshot manager, and reporting system.

Project status

This documentation describes the implementation represented by the NEXIS v9.5.0 source snapshot.

The project is under active development. Features described here are implemented in the examined source unless explicitly identified as a limitation or compatibility boundary. The presence of a feature in the code does not imply that every hardware configuration or distribution has been independently validated.

⸻

2. Architecture

NEXIS is divided into two primary components:

1. NEXIS Desktop Application
2. NEXIS Recovery Engine (nexis-core)

They are related, but they do not have the same responsibilities or execution model.

2.1 NEXIS Desktop Application

The graphical application is written in Python and uses:

* GTK4 for the interface.
* libadwaita for the desktop application framework.
* PyGObject for Python-to-GTK integration.
* Python subprocess management for system commands.
* Threading for background operations.
* GLib for GTK main-loop scheduling and UI updates.

The desktop application provides the primary user interface and coordinates operations such as package installation, driver configuration, diagnostics, service management, and recovery installation.

Its responsibilities include:

* Presenting system-management features.
* Displaying application and package information.
* Managing user interactions.
* Requesting administrative authentication when required.
* Executing package and system commands.
* Running background detection and diagnostic operations.
* Displaying progress and operation results.
* Maintaining application operation history.
* Coordinating installation and removal of the Recovery subsystem.

The GUI is not intended to be the recovery engine itself. The recovery engine can execute independently through its command-line interface.

2.2 NEXIS Core

nexis-core is a separate Python package embedded inside the main application as a Base64-encoded ZIP archive.

During Recovery installation, the archive is extracted and deployed to the appropriate system locations.

The Core is responsible for:

* Collecting system state.
* Validating critical system components.
* Comparing live state with stored snapshots.
* Diagnosing detected problems.
* Constructing repair plans.
* Resolving repair dependencies.
* Executing repair operations.
* Creating and managing snapshots.
* Producing human-readable and structured reports.
* Performing boot-time health checks.
* Monitoring KDE Plasma sessions.

This separation allows the Recovery engine to operate independently of the graphical application.

2.3 Architectural separation

The project uses distinct execution environments for ordinary desktop management and recovery operations.

Component	Primary responsibility
GTK4 application	User interface and system-management controls
Desktop command layer	Package operations and administrative commands
nexis-core	System inspection, diagnosis, planning, and recovery
systemd services	Scheduled boot checks and desktop-session monitoring
EFI deployment	Recovery engine files available from the existing EFI filesystem
Recovery TTY	Text-based recovery interface outside the normal desktop session

The Recovery engine does not depend on the GTK interface being operational.

This is particularly important when the problem being diagnosed involves the graphical desktop itself.

⸻

3. Supported Platform and Distribution Compatibility

3.1 Primary target: CachyOS

NEXIS is branded and configured as a CachyOS toolkit.

Its package-management workflow uses the Arch Linux package ecosystem:

* pacman
* yay
* AUR package definitions
* systemd
* mkinitcpio
* CachyOS hardware detection (chwd)

The GPU driver installer specifically uses CachyOS hardware profiles.

The project therefore targets CachyOS as its primary environment.

3.2 Arch Linux ecosystem

Several application and package-management features rely on tools and conventions shared by Arch-based distributions.

Examples include:

* Installing official repository packages through pacman.
* Installing AUR packages through yay.
* Updating installed packages through yay.
* Managing package lists through pacman -Qqe and yay -Qqe.
* Rebuilding initramfs with mkinitcpio.
* Managing system services through systemd.

The availability of these commands does not automatically make every feature compatible with every Arch-based distribution.

3.3 Distribution detection

The desktop application reads /etc/os-release and extracts the distribution ID and human-readable distribution name.

The driver installer distinguishes CachyOS from other distributions.

On CachyOS, it can proceed through the CachyOS chwd hardware-profile mechanism after presenting the relevant warning.

On other distributions, the installer warns that:

* Their own official GPU driver installation method should be preferred.
* The NEXIS driver workflow depends on CachyOS chwd profiles.
* chwd must be installed and compatible.
* Driver changes can prevent the graphical environment from starting.

The actual driver installation path refuses to execute the CachyOS-specific configuration workflow on a non-CachyOS distribution.

Important: NEXIS does not currently implement a universal GPU driver installer for every Linux distribution.

3.4 Desktop environment compatibility

The main interface uses GTK4 and libadwaita.

The recovery subsystem includes a KDE Plasma-specific crash monitor.

The Plasma monitor watches:

* plasmashell
* KWin

It does not claim to monitor GNOME, XFCE, or every other desktop environment.

The system diagnostics and core inspection components are separate from that Plasma-specific monitor.

⸻

4. Desktop Application Features

4.1 Main interface and navigation

The application provides a categorized navigation interface with dedicated sections for system management and maintenance.

The navigation includes:

* Apps
* Advanced System Fixing
* System
* Power
* Screen
* Update Apps
* Packages
* History
* Diagnostics
* Recovery System

The application also provides:

* Global search.
* Category-based navigation.
* Application search and filtering.
* Operation progress indicators.
* Download progress banners.
* Background task cancellation controls.
* An integrated terminal panel.
* About and application-uninstall controls.

4.2 Global search

The global search interface searches across registered application and system-management entries.

It is not restricted to installed applications.

Searchable entries include categories such as:

* Applications.
* Gaming software.
* Windows compatibility tools.
* System fixes.
* Drivers.
* Services.
* System utilities.
* Update and package-management sections.

Selecting a search result navigates to the corresponding application section or feature.

The global search is separate from the application-specific search field.

4.3 Application catalog

NEXIS includes a categorized application catalog.

The application list contains software definitions, package identifiers, descriptions, categories, and package update commands.

The available catalog includes the following applications.

Gaming

* Discord
* Steam

Entertainment

* Spotify
* VLC
* Kodi
* Stremio

Productivity and creative software

* Visual Studio Code
* Obsidian
* LibreOffice
* GIMP
* Inkscape
* Blender

Browsers

* Firefox
* Brave
* Chromium
* Vivaldi
* Opera

System tools

* Timeshift
* GParted
* HardInfo
* Neofetch
* Stacer
* Flatpak
* htop
* btop
* OpenRGB
* EasyEffects

Communication

* Telegram Desktop
* Signal
* Slack
* Zoom
* Element

Development and infrastructure

* Docker
* Node.js
* Python
* Rust
* Go
* PostgreSQL
* MySQL / MariaDB
* Redis
* Jenkins

Multimedia

* Kdenlive
* OBS Studio
* Audacity
* HandBrake
* MKVToolNix

The catalog supports application search, category filtering, installation, and installed-application detection.

Application icons are loaded through the application’s icon-handling system, which includes an icon cache and asynchronous icon retrieval.

4.4 Batch application installation

NEXIS supports batch installation for selected catalog groups.

The interface includes:

* Install All for the gaming application group.
* Install All for the useful-tools group.
* Individual application installation.

Batch operations use the package definitions associated with each application.

The interface also tracks installation progress and reports command results.

4.5 Application removal

The application includes an uninstall workflow.

It provides:

* An uninstall confirmation interface.
* A separate sudo authentication flow.
* Installed-package inspection.
* User-directory scanning as part of the uninstall workflow.
* Package removal operations.
* Operation history integration through the corresponding installation workflow.

The uninstall interface separates authentication from the final uninstall action.

4.6 Windows application compatibility

NEXIS provides a dedicated Windows compatibility section.

Its catalog contains:

Software	Purpose
Wine + Winetricks	Windows application and game compatibility
ProtonGE	Enhanced Proton compatibility for Steam games
Bottles	Graphical management of Windows software environments
PlayOnLinux	Wine-based application and game management

The section presents Windows compatibility software through the package-management interface.

It does not claim that every Windows application or game is guaranteed to run.

⸻

5. Gaming Tools

NEXIS includes a dedicated gaming software section.

The available gaming tools are:

Tool	Purpose
Lutris	Linux gaming platform
Heroic Games Launcher	Epic Games, GOG, and Amazon Games launcher
Wine	Windows application compatibility
ProtonUp-Qt	Proton-GE and Wine-GE management
SteamTinkerLaunch	Advanced Steam game launch configuration
MangoHud	In-game performance overlay
GameMode	Gaming performance optimization

The gaming section supports batch installation.

These tools provide the software foundation for Linux gaming workflows. They do not constitute a universal game compatibility layer implemented by NEXIS itself.

⸻

6. System Fixes and Maintenance

NEXIS includes predefined system operations for common Linux problems.

These operations are organized into quick fixes, advanced system fixes, display fixes, networking fixes, audio fixes, maintenance operations, and power-management tools.

6.1 Common quick fixes

Bluetooth repair

The Bluetooth fix:

* Enables the Bluetooth systemd service.
* Unblocks Bluetooth through rfkill.
* Restarts the Bluetooth service.

Wi-Fi repair

The Wi-Fi fix:

* Restarts NetworkManager.
* Unblocks Wi-Fi through rfkill.
* Enables NetworkManager.

Package cache cleanup

The cache-cleaning operation uses the package-management tooling to remove cached packages.

Full package update

The full update operation executes a package update through yay.

It updates the package environment using the Arch package ecosystem.

Advanced cleanup

The advanced cleanup operation combines several maintenance tasks:

* Pacman package-cache cleanup.
* Removal of orphan packages.
* AUR package-cache cleanup.
* Journal log size reduction.
* Thumbnail cache cleanup.

The journal cleanup operation limits the journal to approximately 100 MB.

⸻

7. Advanced System Fixing

The Advanced System Fixing section groups fixes into the following categories:

* Networking.
* Sound.
* System.
* Maintenance.
* Power.
* Diagnostics.

The available advanced fixes include the following.

7.1 Networking

Full Wi-Fi Diagnostic and Fix

The advanced Wi-Fi workflow performs a more detailed operation than the quick Wi-Fi fix.

It includes:

* Hardware checks.
* NetworkManager restart.
* rfkill checks and unblocking.
* Network scanning.
* Final status reporting.

Full Bluetooth Diagnostic and Fix

The advanced Bluetooth workflow includes:

* Bluetooth hardware checks.
* Kernel-module reload operations.
* rfkill unblocking.
* Bluetooth service restart.
* Final status reporting.

7.2 Audio

No Sound Fix

The no-sound workflow:

* Installs or checks required audio packages.
* Uses PipeWire components.
* Includes pipewire-pulse.
* Includes pipewire-alsa.
* Includes WirePlumber.
* Restarts the relevant user audio services.
* Includes a PulseAudio fallback path.

Advanced Audio Diagnosis and Repair

The advanced audio workflow addresses several common audio problems, including buffer configuration, power-saving behavior, firmware availability, and XRUN inspection.

It contains a staged procedure.

Step 1 — PipeWire buffer configuration

Creates:

/etc/pipewire/pipewire.conf.d/99-buffer.conf

The configuration sets:

* default.clock.quantum = 1024
* default.clock.min-quantum = 512
* default.clock.max-quantum = 2048

Step 2 — Intel HDA power-saving configuration

Checks the current snd_hda_intel power-saving parameter.

If the parameter indicates that power saving is active, the workflow writes:

options snd_hda_intel power_save=0

to:

/etc/modprobe.d/audio.conf

It marks the initramfs for rebuilding when this configuration changes.

Step 3 — Firmware packages

Attempts to install:

* linux-firmware
* sof-firmware

Step 4 — Initramfs rebuilding

If a kernel module configuration change requires it, the workflow detects the bootloader-related environment and selects an appropriate initramfs rebuilding path.

It includes handling for:

* limine-mkinitcpio
* Limine-related update tooling.
* mkinitcpio -P for the other supported paths.

Step 5 — Audio service restart and XRUN inspection

Restarts the PipeWire-related user services and checks WirePlumber status.

It also uses pw-top when available to inspect live audio processing information.

The interface explains that XRUN monitoring can be performed manually if further investigation is necessary.

Step 6 — ASUS-specific audio step

The advanced audio workflow includes an additional ASUS-specific procedure.

It reads the Intel HDA enable_msi parameter, changes the selected value, writes the corresponding modprobe configuration, and rebuilds initramfs.

This step is presented separately from the ordinary audio procedure.

The workflow can require a reboot for the changes to take effect.

7.3 Boot and initramfs

Boot Issues Fix

The boot-related quick fix rebuilds initramfs using:

mkinitcpio -P

It informs the user that a reboot is required to apply the rebuilt image.

The independent Recovery engine provides deeper boot-component inspection and repair planning.

7.4 System clock

Wrong Clock / Time Fix

The time synchronization fix:

* Enables NTP through timedatectl.
* Enables and starts systemd-timesyncd.
* Displays the resulting time-synchronization status.

7.5 Printer support

Printer Fix

The printer workflow:

* Installs CUPS and CUPS filters when required.
* Enables and starts the CUPS service.
* Provides the local CUPS management address:

http://localhost:631

7.6 Power management

The power-management section includes:

* TLP.
* auto-cpufreq.

TLP is presented as a laptop power-management optimizer.

auto-cpufreq is presented as an automatic CPU-frequency and power-management tool.

7.7 Display and NVIDIA fixes

The display section includes several dedicated operations.

NVIDIA DRM Modeset

The operation adds:

nvidia_drm.modeset=1

to the GRUB configuration path.

It is intended to address display initialization problems associated with NVIDIA DRM modesetting.

Screen tearing

The screen-tearing fix:

* Installs picom.
* Applies a VSync-related configuration.
* Targets the X11 display environment.

It should not be described as a universal Wayland screen-tearing fix.

Maximum refresh rate

The maximum-refresh-rate operation detects connected displays and applies the highest supported refresh rate identified by its display-detection logic.

NVIDIA Secure Boot warning

The Secure Boot operation checks Secure Boot status and presents a warning related to NVIDIA DKMS driver signing and Secure Boot configuration.

It is a diagnostic/warning feature, not a complete Secure Boot key-management implementation.

⸻

8. GPU Detection and Driver Configuration

NEXIS includes a GPU detection and driver configuration section.

8.1 GPU detection

The detection workflow executes:

lspci -nnk

It searches for display-related PCI devices, including:

* VGA-compatible controllers.
* 3D controllers.
* Display controllers.

It recognizes the following GPU vendors:

* NVIDIA.
* AMD.
* Intel.

The detection logic extracts:

* GPU vendor.
* GPU model.
* PCI identification information.
* Kernel driver currently in use, when reported.

The detection process runs in a background thread so that the GTK interface remains responsive.

8.2 Driver profiles

The driver interface includes three profile categories:

NVIDIA

Uses the CachyOS NVIDIA hardware profile.

AMD

Uses CachyOS-supported AMD graphics, Vulkan, firmware, and media package profiles.

Intel

Uses CachyOS Intel graphics profiles and generation-appropriate media packages.

8.3 CachyOS hardware configuration

The driver installation workflow uses:

chwd

It checks for the availability of the CachyOS hardware detection utility and executes the matching hardware-profile configuration operations.

The workflow covers PCI device classes:

* 0300
* 0302
* 0380

It applies the relevant CachyOS hardware configuration profiles through chwd --autoconfigure.

The interface warns users before performing driver changes.

A reboot may be required.

Compatibility boundary: GPU detection is separate from driver installation. The detection logic recognizes NVIDIA, AMD, and Intel devices, but the driver configuration workflow depends on CachyOS chwd profiles and is intended for CachyOS.

⸻

9. Performance and System Services

9.1 Performance tools

The performance section provides access to performance-related utilities.

The current implementation includes GameMode as a dedicated performance tool.

It allows the user to enable the corresponding gaming performance package through the application.

9.2 Services manager

The Services Manager exposes selected systemd services through the graphical interface.

The current service catalog includes:

Service	Unit	Purpose
NetworkManager	NetworkManager	Network connectivity
Bluetooth	bluetooth	Bluetooth device support
CUPS	cups	Printer support
SSH Daemon	sshd	Remote SSH access
Reflector	reflector	Mirror-list updating

The service manager supports:

* Refreshing service status.
* Inspecting the current service state.
* Toggling service activation through the system service-management workflow.

The interface is intended to make selected daemon-management operations accessible without requiring users to manually enter systemctl commands.

⸻

10. Power Management and Display Configuration

10.1 Sleep and screen timeout

The Power section includes a Sleep / Screen Timeout control.

The user can specify the number of minutes before the system enters the configured sleep behavior.

A value of 0 represents never.

10.2 Display-related operations

The Screen section groups display and NVIDIA-related fixes together.

Its current functionality includes:

* NVIDIA DRM modeset configuration.
* X11 screen-tearing configuration.
* Connected-display refresh-rate detection.
* Secure Boot status warning for NVIDIA DKMS-related configurations.

⸻

11. Package Management

NEXIS provides a dedicated package-management section.

It separates official repository packages from AUR packages.

11.1 Pacman package list backup

The Pacman backup workflow uses:

pacman -Qqe

This retrieves explicitly installed packages.

The resulting list can be saved for later restoration.

11.2 Pacman package list restoration

The restoration workflow reads the saved package list and installs the listed packages through:

pacman -S --needed

This avoids reinstalling packages that are already present.

11.3 AUR package list backup

The AUR backup workflow uses:

yay -Qqe

The resulting list is saved separately from the official repository package list.

11.4 AUR package list restoration

The AUR restoration workflow reads the saved list and reinstalls the listed packages through yay.

11.5 Why the lists are separate

Official repository packages and AUR-installed packages use different package-management workflows.

NEXIS therefore provides separate backup and restoration operations rather than treating every installed package as belonging to one undifferentiated list.

Important: These operations back up explicitly installed package names. They are not full disk images, filesystem snapshots, or complete backups of application configuration and personal data.

⸻

12. Application Updates

The Update Apps section provides a dedicated interface for checking and updating installed catalog applications.

It includes:

* Update status display.
* Check for Updates.
* Update All.
* Individual application update operations.
* Per-application update status.
* Progress reporting.

The update workflow uses package-specific update commands associated with the application catalog.

The interface distinguishes applications that have not yet been checked from applications for which an update result has been obtained.

⸻

13. Integrated Terminal

NEXIS includes an integrated terminal panel.

The terminal provides:

* Command input.
* Command execution.
* Standard output display.
* Standard error display.
* Success and error output formatting.
* Terminal clearing.
* Terminal visibility toggling.
* Command execution history.

The terminal is integrated into the application interface.

It also acts as a visible output surface for operations initiated through application controls.

This makes it possible to inspect command execution results without opening a separate terminal window.

The terminal is not the same component as the independent nexis-core recovery CLI.

⸻

14. Administrative Authentication

NEXIS includes an application-level sudo authentication workflow.

It provides:

* A dedicated sudo password input.
* Authentication verification.
* An authentication status indicator.
* Root-access requirement overlays.
* Action gating for operations that require administrative privileges.
* Separate uninstall authentication handling.
* Authentication cleanup when the application closes.

Operations requiring system-level changes are gated behind the authentication workflow.

The application displays authentication requirements before allowing protected operations to proceed.

⸻

15. Operation Progress, History, and Undo

15.1 Task progress

NEXIS provides task progress interfaces for long-running operations.

These include:

* Progress banners.
* Download progress indicators.
* Operation status text.
* Task cancellation controls.
* Completion and failure status.

Background work is separated from GTK interface updates to avoid blocking the main interface during long-running operations.

15.2 Operation history

The History section records application operations.

It includes:

* Operation history entries.
* Operation descriptions.
* History clearing.
* A dedicated history interface.

15.3 Undo support

NEXIS includes an undo mechanism for operations that register a corresponding undo action.

The interface displays an undo bar and allows the user to invoke the registered undo operation.

Undo is operation-dependent. It should not be interpreted as a universal rollback mechanism capable of reversing every package, filesystem, driver, or system configuration change.

⸻

16. System Diagnostics

The Diagnostics section provides a dedicated system information and diagnostic workflow.

It includes:

* Run Scan.
* Diagnostic result collection.
* Diagnostic result presentation.
* Markdown report export.
* Plain-text report export.
* HTML report export.

The available report formats are:

Format	Extension
Markdown	.md
Plain text	.txt
HTML	.html

The diagnostic collection process runs in a background thread.

The results are rendered in the graphical interface and can be exported for later inspection.

This diagnostic interface is separate from the more specialized state-comparison and repair functionality in nexis-core.

⸻

17. NEXIS Recovery System

The Recovery System is one of the central components of NEXIS.

It is designed to provide system inspection and repair capabilities outside the ordinary desktop application environment.

Unlike the main application, the recovery engine does not require the GTK interface to operate.

17.1 Recovery features

The Recovery section provides:

* Recovery installation.
* Recovery reinstallation.
* Recovery status inspection.
* System snapshots.
* System health checks.
* Bootloader detection.
* EFI partition detection.
* Recovery boot-entry registration.
* Boot-time health checks.
* KDE Plasma crash monitoring.
* Text-based recovery interface.
* Recovery uninstallation.

17.2 Recovery installation

The installation workflow begins with a prerequisite and environment inspection.

Before modifying the system, NEXIS checks whether the required software, libraries, boot files, and EFI environment are available.

The installation process is designed to stop when required conditions are not satisfied.

17.3 Installation prerequisites

The current implementation checks for:

Python

* Python 3.11 or newer.
* Pydantic 2 or newer.

Package management

* Pacman.

System and boot utilities

* Python 3.
* systemctl.
* systemd-run.
* findmnt.
* lsblk.
* mount.
* install.
* cp.
* rm.
* mv.
* df.
* find.
* mkdir.
* chown.
* chmod.
* clear.
* file.
* mkinitcpio.
* journalctl.
* loginctl.
* pgrep.
* getent.

The installer checks whether the necessary commands are available and identifies missing packages where possible.

It also checks:

* Python dependencies.
* Active bootloader.
* EFI partition availability.
* Kernel files.
* Initramfs files.
* Root filesystem identification.
* Filesystem and mount readiness.
* Available space on the selected EFI filesystem.

Installation remains paused when a blocking prerequisite is not satisfied.

17.4 Bootloader detection

NEXIS Recovery recognizes three bootloader configurations:

1. Limine.
2. GRUB.
3. systemd-boot.

The detection logic uses information from the active boot environment and the available bootloader configuration files.

It considers:

* UEFI boot status.
* The current firmware boot entry.
* efibootmgr.
* bootctl.
* Existing bootloader configuration files.
* Mounted EFI filesystem locations.

The supported EFI mount locations include:

* /efi
* /boot/efi
* /boot

The installer attempts to identify the active bootloader rather than installing an unrelated bootloader.

It adds a NEXIS Recovery entry to the detected loader.

It does not intentionally add GRUB when Limine is active.

17.5 EFI partition detection

Recovery installation searches for an existing mounted EFI System Partition.

It checks the filesystem type and uses the active firmware boot information when available.

When the firmware exposes the active GPT partition GUID, NEXIS compares it with the mounted EFI partition’s PARTUUID.

When the active partition cannot be identified through that information, it only accepts an unambiguous mounted FAT filesystem candidate.

The installer does not treat arbitrary partitions as an EFI partition.

It does not format or create a replacement EFI partition.

17.6 Recovery engine deployment

The recovery engine is embedded in the main NEXIS application as a ZIP archive.

The installation workflow extracts the embedded engine into a staging location before deploying it.

The implementation maintains separate copies for the normal system environment and the EFI recovery environment.

The system-side recovery engine is installed under:

/usr/lib/nexis/nexis-core/

The EFI-side engine is installed under the existing EFI filesystem in:

EFI/nexis-core/

The application also maintains a local staging copy under its user data directory.

The deployment workflow uses staging and replacement paths to avoid writing an incomplete archive directly over the active installed copy.

17.7 Recovery installation state and rollback

The installation process uses explicit installation steps and tracks which steps have completed.

It maintains an installation journal and records installed components.

The workflow uses temporary .new-* and .old-* paths for staged replacement and backup handling.

When an operation fails, the installer uses the recorded state to perform cleanup or restore previously existing components where possible.

The installation process also records its installed components in a manifest:

/usr/lib/nexis/recovery-install.json

This manifest is used by the Recovery status and removal workflows.

The recovery installer tracks installation records for components such as:

* Recovery engine.
* EFI Recovery engine.
* Python dependencies.
* systemd service files.
* Enabled services.
* Recovery boot entry.
* Recovery logs and state directories.
* Recovery installation manifest.

17.8 Recovery services

The installer creates systemd units for Recovery-related tasks.

The current service set includes:

* nexis-recovery.service
* nexis-recovery-tty.service
* nexis-recovery-boot-failure.service
* nexis-plasma-watch.service
* nexis-plasma-recovery.service

The health-check service is designed to run as a non-boot-critical one-shot operation after the multi-user target.

It runs under the nobody account.

It uses a short timeout so that a health check does not indefinitely delay graphical login.

The boot-failure service is connected through the health-check service’s OnFailure behavior.

It is not enabled as an ordinary always-running recovery interface.

The KDE monitoring and recovery services handle the desktop-session monitoring workflow separately.

17.9 Recovery directories

The installer prepares the following system directories:

Location	Purpose
/usr/lib/nexis/	System-side NEXIS installation
/usr/lib/nexis/nexis-core/	Installed Recovery engine
/var/log/nexis-recovery/	Recovery logs
/var/lib/nexis-recovery/	Recovery state
/var/lib/nexis-recovery/snapshots/	Shared Recovery snapshot storage
EFI filesystem	EFI-accessible Recovery engine

The Recovery logger can also resolve its storage location according to its execution environment.

In recovery-partition mode, it can use /nexis when that location is available and writable.

⸻

18. Boot-Time Health Checks

NEXIS Recovery includes a boot-time health-check mechanism.

The purpose is to inspect important system components during startup and detect critical issues before the desktop is used.

The health check is designed to remain quiet when the system is healthy.

It does not open the recovery interface during every normal boot.

If a critical finding is detected, the failure-handling service can open the text-based Recovery interface on TTY1.

The user is presented with an explicit recovery decision.

The system can therefore distinguish between:

* A normal boot.
* A boot with non-critical findings.
* A boot with critical system findings requiring attention.

The boot-time audit focuses on critical storage, kernel, and bootloader conditions.

It is not intended to turn every configuration difference into a boot failure.

⸻

19. KDE Plasma Crash Monitoring

NEXIS includes a dedicated KDE Plasma monitoring subsystem.

The module is:

nexis.plasma_watch

It watches active KDE Plasma sessions and checks the relevant desktop processes.

The monitored processes include:

* plasmashell
* KWin

The monitor identifies active KDE sessions and tracks whether the desktop shell and compositor remain available.

When a desktop process remains stopped beyond the detection period, or the shell fails to start within the startup grace period, the monitor treats the condition as a desktop failure.

It can trigger the NEXIS Recovery interface on TTY1.

The recovery screen can show recent KDE crash information and offer recovery or skip choices.

The user can choose to skip recovery without automatically applying package changes.

This feature is specifically designed for KDE Plasma.

It does not claim compatibility with GNOME or other desktop environments.

⸻

20. NEXIS Core: Internal Modules

The Recovery engine is organized into independent Python modules.

The embedded archive contains the following structure:

nexis-core/
├── README.md
├── pyproject.toml
├── examples/
│   └── sample_state.json
├── tests/
└── nexis/
    ├── __init__.py
    ├── cli.py
    ├── state.py
    ├── schema.py
    ├── diagnosis.py
    ├── checker.py
    ├── logger.py
    ├── snapshot.py
    ├── planner.py
    ├── repair.py
    ├── reporter.py
    ├── plasma_watch.py
    └── collectors/
        ├── __init__.py
        ├── boot.py
        ├── initramfs.py
        ├── storage.py
        ├── packages.py
        └── kernel.py

Each module has a defined responsibility.

20.1 cli.py — Command-line interface

The CLI is the main entry point for the independent Recovery engine.

It exposes commands for:

* Boot-time health checks.
* Quick system checks.
* Full diagnosis.
* Repair-plan generation.
* Confirmed repair execution.
* KDE Plasma crash recovery.
* Snapshot management.
* Recovery log inspection.

The CLI coordinates the underlying Core modules.

It can execute independently of the GTK application.

Available command groups

The current CLI implementation includes:

Command	Purpose
boot-check	Boot-time system health audit
check	Quick system audit
diagnose	Full system diagnosis
plan	Generate a repair plan without executing it
repair	Diagnose, plan, request confirmation, and execute repairs
plasma-recovery	KDE Plasma crash explanation and confirmed package repair
snapshot	Create, list, and delete snapshots
log	Display the log directory or latest log

The repair workflow presents the diagnosis and repair plan before execution.

High-risk steps receive additional confirmation handling.

A pre-repair snapshot is taken automatically by the repair workflow.

The CLI also supports an explicit skip path so the user can leave Recovery without applying repairs.

20.2 state.py — System state collection

The state module coordinates the collection of system information.

It gathers the available information from the individual collector modules and constructs a unified NEXIS system-state object.

It also includes fallback handling for failed collectors.

A failed collection operation is marked as a collection failure instead of being silently represented as valid empty system information.

This prevents the diagnostic engine from interpreting unavailable information as a real system configuration.

20.3 schema.py — Data models

The schema module defines the data structures used throughout the Recovery engine.

It includes:

* Severity definitions.
* Risk definitions.
* Boot-mode definitions.
* Comparable field structures.
* System metadata.
* Partition models.
* Storage models.
* Kernel models.
* Boot models.
* Initramfs models.
* Critical package models.
* Root system-state models.

The models provide a consistent representation of the system state.

They also provide explicit comparison and validation behavior for the diagnostic workflow.

20.4 collectors/boot.py — Bootloader collector

The boot collector detects and inspects bootloader information.

It includes logic for:

* Boot-mode detection.
* Active bootloader identification.
* Configuration-file inspection.
* Boot-entry existence checks.
* Boot configuration collection.

It recognizes the supported bootloader types and uses the active firmware boot information where available.

20.5 collectors/initramfs.py — Initramfs collector

The initramfs collector locates the installed initramfs image and collects its relevant information.

It uses filesystem matching rather than relying exclusively on a fixed list of kernel image names.

It also calculates SHA-256 checksums for relevant initramfs files.

The collector is designed to recognize different kernel variants instead of assuming that every system uses the same kernel package name.

20.6 collectors/storage.py — Storage collector

The storage collector inspects the storage configuration.

It uses lsblk information and related system data.

Its responsibilities include:

* Enumerating storage devices.
* Flattening the storage-device hierarchy.
* Identifying partitions.
* Collecting mount points.
* Inspecting read-only mount state.
* Validating relevant /etc/fstab entries.
* Associating mount points with partitions.

The collector uses conservative validation for filesystem and mount-source types that cannot be safely interpreted as ordinary block-device references.

20.7 collectors/packages.py — Package collector

The package collector inspects package-management state.

It includes:

* Package database integrity checks.
* Critical package inspection.
* Installed package version collection.
* Repository metadata lookup where available.

The collector distinguishes local installed-package information from optional repository metadata.

It uses timeouts for operations that may require repository access.

This is particularly relevant during early boot, where network availability cannot be assumed.

20.8 collectors/kernel.py — Kernel collector

The kernel collector inspects:

* Running kernel version.
* Installed kernel version.
* Kernel command line.

It provides the kernel-related data used by the state comparison and diagnosis systems.

20.9 checker.py — State comparison engine

The Checker compares live system state against either:

* A stored snapshot.
* Schema-defined expected values.

It generates structured differences for the diagnostic subsystem.

It checks relevant system sections, including:

* Storage.
* Kernel.
* Boot.
* Initramfs.
* Critical packages.

The Checker distinguishes between snapshot comparison and ordinary audit mode.

When a snapshot exists, it can compare current state against the recorded baseline.

Without a snapshot, it does not fabricate version mismatches merely because no baseline is available.

It also skips sections whose collection failed, preventing false findings caused by incomplete data.

20.10 diagnosis.py — Diagnosis engine

The Diagnoser interprets the raw differences produced by the Checker.

It transforms technical differences into structured findings.

The diagnosis engine covers:

* Storage problems.
* Kernel problems.
* Bootloader problems.
* Initramfs problems.
* Critical package problems.

Findings include severity and repair-related information.

The diagnosis engine distinguishes between different types of changes instead of treating every difference as equally dangerous.

For example, an initramfs checksum change is not automatically classified as a critical failure.

It can consider whether a kernel update explains the change.

This makes the diagnosis context-aware rather than relying on a simple checksum mismatch rule.

20.11 planner.py — Repair planner

The Planner converts diagnosis findings into an ordered repair plan.

It uses an action catalogue and dependency expansion.

Its responsibilities include:

* Mapping findings to repair actions.
* Expanding required dependencies.
* Removing duplicate actions.
* Ordering dependent operations.
* Identifying high-risk operations.
* Producing an ordered list of repair steps.

The planner distinguishes between repair operations that are relatively routine and operations that can directly affect system bootability.

Kernel reinstallation and bootloader reinstallation are treated as high-risk operations.

It also avoids assuming that every initramfs problem requires a kernel reinstall.

If both problems are independently detected, the planner can order the operations so that the initramfs is rebuilt against the repaired kernel.

The Planner produces the plan; it does not itself execute the system modifications.

20.12 repair.py — Repair execution engine

The repair module implements the execution side of the repair workflow.

It contains:

* Repair-step result structures.
* Repair action handlers.
* Package reinstall operations.
* Kernel-related repair operations.
* Initramfs rebuilding operations.
* Bootloader-related repair operations.
* Execution logging.
* Result aggregation.

The Executor processes the steps supplied by the Planner.

It records each operation’s result and continues with remaining steps when appropriate.

The repair process is separated from diagnosis and planning so that the system can display and confirm the proposed changes before executing them.

20.13 snapshot.py — Snapshot manager

The SnapshotManager stores and manages system-state snapshots.

A snapshot is a structured record of the collected system state.

It is not a disk image.

It does not represent a full backup of personal files.

The snapshot subsystem supports:

* Creating snapshots.
* Loading snapshots.
* Loading the latest snapshot.
* Listing snapshots.
* Deleting snapshots.
* Snapshot metadata.
* Snapshot retention and pruning.

Snapshots are stored as JSON-based state records.

The manager can distinguish snapshot types, including manual and automatically generated records.

The snapshot system also enforces a retention limit by pruning older snapshots when the configured maximum is exceeded.

20.14 logger.py — Logging subsystem

The logging module provides a shared logging interface for the Recovery engine.

It includes:

* Log-directory resolution.
* File logging.
* Console logging.
* Session log files.
* A latest.log reference.
* Quiet-mode handling.
* Fallback behavior when file logging is unavailable.

The logger is designed not to prevent Recovery from starting simply because its preferred log directory is unavailable or read-only.

It can fall back to console-only logging when necessary.

20.15 reporter.py — Reporting subsystem

The Reporter converts diagnosis and repair results into readable output.

It supports:

* Terminal text reports.
* Severity-related formatting.
* Finding summaries.
* Repair-plan summaries.
* Repair execution results.
* Structured dictionary output.

The structured output is suitable for integration with the GUI or other consumers.

This separates the internal diagnostic representation from the way results are presented.

20.16 plasma_watch.py — KDE Plasma monitoring

The Plasma Watch module monitors active KDE Plasma sessions.

It identifies sessions, checks relevant desktop processes, and detects persistent shell or compositor failures.

It can trigger the Recovery workflow when a desktop crash condition is detected.

The module is independent of the main GTK application.

⸻

21. How the Recovery Engine Works

The Core follows a structured processing pipeline.

                 SYSTEM
                   |
                   v
            State Collection
                   |
                   v
             System Models
                   |
                   v
             State Checker
                   |
                   v
          Raw Difference Results
                   |
                   v
              Diagnoser
                   |
                   v
          Structured Findings
                   |
                   v
               Planner
                   |
                   v
          Ordered Repair Plan
                   |
                   v
         User Confirmation
                   |
                   v
          Pre-Repair Snapshot
                   |
                   v
              Executor
                   |
                   v
          Repair Step Results
                   |
                   v
              Reporter
                   |
                   v
          Final Recovery Report

21.1 State collection

The engine starts by collecting information about the current system.

The collector modules inspect relevant storage, kernel, bootloader, initramfs, and package information.

The collected data is normalized into NEXIS state models.

21.2 State checking

The Checker compares the collected information against an available snapshot or the schema’s expected conditions.

It produces raw differences.

At this stage, the system identifies what differs without automatically assuming that every difference is a fault.

21.3 Diagnosis

The Diagnoser interprets the differences.

It evaluates their meaning and assigns structured findings.

The diagnostic result distinguishes between different severity and risk conditions.

21.4 Planning

The Planner translates findings into repair actions.

It expands dependencies and orders the actions.

The output is an inspectable repair plan.

21.5 Confirmation

The CLI displays the findings and proposed repair operations.

The user is asked to confirm the repair process.

High-risk actions receive additional confirmation.

The user can skip the repair operation and leave Recovery without applying the proposed changes.

21.6 Pre-repair snapshot

The repair workflow takes a system-state snapshot before executing the repair plan.

This provides a recorded baseline for subsequent inspection and comparison.

It is important to distinguish this state snapshot from a filesystem rollback or a complete backup.

21.7 Execution

The Executor performs the planned operations.

Each operation produces a result that is recorded by the recovery engine.

21.8 Reporting

The Reporter presents the final findings, repair plan, and execution results.

The CLI uses readable terminal output, while structured output is available for programmatic integration.

⸻

22. Snapshot and State-Comparison Model

NEXIS uses snapshots as structured records of system state.

The snapshot system allows the engine to compare a later system state with a previously recorded state.

This makes it possible to identify changes involving critical components.

The current model covers:

* Storage configuration.
* Kernel information.
* Bootloader information.
* Initramfs information.
* Critical packages.
* System metadata.

The design distinguishes between informational metadata and fields that are meaningful for system comparison.

The snapshot system also accounts for collection failures.

A collector failure does not automatically mean that the corresponding system component is missing or corrupted.

This prevents incomplete collection results from generating misleading differences.

⸻

23. Recovery Interface and User Interaction

NEXIS Recovery includes a text-based recovery environment.

It is designed to remain accessible when the ordinary desktop environment is unavailable.

The interface is associated with the recovery TTY service.

It provides:

* System findings.
* Recovery information.
* Recent relevant logs.
* Explicit recovery choices.
* Skip and exit behavior.

The recovery flow does not automatically execute every detected repair.

It presents the user with the proposed operation and requires confirmation.

The skip path is designed to leave the system without applying the proposed package repairs.

⸻

24. Recovery Uninstallation

NEXIS includes a Recovery removal workflow.

The removal operation is designed to remove the NEXIS Recovery installation rather than the system’s underlying boot infrastructure.

It handles Recovery-related services, files, and its registered boot entry.

The documented behavior explicitly excludes:

* Formatting the EFI partition.
* Removing the EFI partition.
* Changing disk partition layouts.
* Uninstalling the system bootloader itself.

The Recovery status interface also checks whether the Recovery engine and KDE Plasma monitor are installed and active.

⸻

25. Resource and Execution Model

NEXIS is designed as an on-demand system-management application.

Its main interface is a desktop application rather than a continuously running system-management daemon.

The application uses background threads for operations that may take time, including:

* GPU detection.
* Package operations.
* Application checks.
* Service status refreshes.
* Diagnostics.
* Recovery installation.

The integrated GTK interface remains responsible for presenting progress and results.

The Recovery services are separate from the normal application process.

The boot-time health check is configured as a one-shot operation with a timeout.

The Plasma monitor is a separate system service because monitoring a desktop session requires a persistent monitoring process.

This distinction matters when evaluating resource consumption:

* The GUI is active when the user runs the application.
* Individual system operations execute when requested.
* Boot checks run as one-shot tasks.
* Plasma monitoring is handled by its dedicated service.

NEXIS should therefore not be described as a permanently running full-system management daemon.

Actual memory and CPU consumption depend on the operation being performed and the host system.

⸻

26. Technologies Used

Technology	Role
Python 3	Application and Recovery implementation
GTK4	Desktop graphical interface
libadwaita	Desktop UI framework
PyGObject	Python GTK bindings
GLib	Main-loop scheduling and UI integration
subprocess	External system command execution
threading	Background operations
ZIP	Embedded Recovery engine packaging
Base64	Embedding the Recovery archive in the desktop source
Pydantic 2	Structured Core data models and validation
systemd	Recovery services and system integration
systemd-run	Recovery environment scheduling
pacman	Official package management
yay	AUR and package update workflow
mkinitcpio	Initramfs generation
Limine / GRUB / systemd-boot	Supported Recovery boot-entry targets
efibootmgr	UEFI boot-entry inspection
findmnt	Mount and filesystem inspection
lsblk	Storage-device inspection
lspci	PCI hardware and GPU detection
rfkill	Wireless hardware state management
PipeWire	Audio subsystem management
WirePlumber	Audio session management
journalctl	System log inspection
loginctl	Desktop session inspection

⸻

27. Current Compatibility Boundaries

The following distinctions are important when evaluating the project.

Area	Current implementation
Primary distribution	CachyOS
Package ecosystem	Arch Linux / pacman / yay
GPU vendors detected	NVIDIA, AMD, Intel
GPU driver configuration	CachyOS chwd profiles
Recovery bootloaders	Limine, GRUB, systemd-boot
Recovery desktop-crash monitoring	KDE Plasma
Main GUI	GTK4 + libadwaita
Recovery engine	Independent Python CLI
Audio repair	PipeWire/PulseAudio-related workflows
Display tearing fix	X11-oriented picom workflow
Package backups	Explicitly installed package lists
System snapshots	Structured system-state JSON records

NEXIS does not currently claim:

* Universal compatibility with every Linux distribution.
* Universal GPU driver installation across all distributions.
* KDE crash monitoring for GNOME or XFCE.
* A complete disk-image backup system.
* A full personal-file backup system.
* Automatic rollback of every system modification.
* Guaranteed compatibility with every Windows game or application.
* A universal Wayland display-fix mechanism.

These boundaries are intentional distinctions between the implemented features and capabilities that would require additional platform-specific work.

⸻

28. Repository Structure and Packaging

The current source snapshot contains the following primary implementation elements:

NEXIS/
├── nexis.py
└── embedded nexis-core archive
    └── nexis-core/
        ├── README.md
        ├── pyproject.toml
        ├── examples/
        ├── tests/
        └── nexis/
            ├── cli.py
            ├── state.py
            ├── schema.py
            ├── diagnosis.py
            ├── checker.py
            ├── logger.py
            ├── snapshot.py
            ├── planner.py
            ├── repair.py
            ├── reporter.py
            ├── plasma_watch.py
            └── collectors/

The desktop application contains the embedded Core archive.

This means that the Recovery engine does not need to be downloaded separately during the normal Recovery installation workflow.

The archive is decoded and validated before it is used.

The extraction workflow validates archive members and rejects unsafe paths and unsupported archive entries.

The Recovery engine is then staged and deployed to the appropriate system locations.

⸻

29. Design Principles

The current implementation reflects several engineering principles.

Separation of responsibilities

The GUI and Recovery engine have separate responsibilities.

The Recovery engine can operate without the normal graphical application.

Explicit repair planning

The Core separates diagnosis, planning, confirmation, and execution.

The system does not treat identifying a problem as automatic permission to modify the system.

Dependency-aware operations

Repair actions can depend on other operations.

The Planner expands dependencies and determines an execution order.

Risk-aware repair

Operations that can affect system bootability receive higher-risk handling.

Conservative system inspection

Failed collection is distinguished from valid empty system information.

The Checker avoids generating false differences from unavailable data.

Bootloader awareness

Recovery installation detects the active bootloader and targets the existing configuration.

Existing EFI preservation

Recovery installation uses the existing EFI environment rather than treating EFI as a disposable installation target.

Independent recovery execution

The recovery engine is separate from the desktop UI.

This allows it to be used when the normal desktop environment is unavailable.

Observable operations

NEXIS exposes command output, operation progress, history, diagnostic findings, and repair results.

⸻

30. Summary

NEXIS combines a desktop system-management interface with a dedicated Linux Recovery engine.

The desktop application provides:

* Application management.
* Gaming software management.
* Windows compatibility tooling.
* GPU detection and CachyOS driver configuration.
* System maintenance.
* Networking and audio fixes.
* Display troubleshooting.
* Power management.
* Service management.
* Package-list backup and restoration.
* Application updates.
* An integrated terminal.
* Operation history and undo support.
* System diagnostics and report export.

The Recovery engine provides:

* Independent CLI operation.
* System-state collection.
* Structured system models.
* Storage, kernel, bootloader, initramfs, and package inspection.
* Snapshot-based comparison.
* Context-aware diagnosis.
* Risk-aware repair planning.
* Dependency resolution.
* Confirmed repair execution.
* Pre-repair state snapshots.
* Structured and terminal reporting.
* Boot-time health checks.
* Limine, GRUB, and systemd-boot integration.
* KDE Plasma crash monitoring.
* Text-based Recovery access.
* Recovery installation and removal.

The central design goal is to bring system management and recovery into one coherent platform while keeping the graphical interface separate from the engine responsible for inspecting and repairing the operating system.

NEXIS is intended to make Linux system maintenance more accessible without removing the ability to inspect, understand, and control the underlying operations.
