# Dotfiles

My personal dotfiles, managed with [chezmoi](https://www.chezmoi.io/) and version-controlled with Git.

This repository contains my configuration files, preferences, and development environment settings.

The repository tracks configurations for **macOS and Fedora Linux**. The installation guide also covers installing chezmoi on Windows.

## What's included?

### Shell

- Bash — Fedora shell configuration with Starship and an eza alias
- [Zsh](https://www.zsh.org/) — Unix shell
- [Oh My Zsh](https://ohmyz.sh/) — Zsh configuration framework
- [zsh-autosuggestions](https://github.com/zsh-users/zsh-autosuggestions) — Fish-like autosuggestions
- [Starship](https://starship.rs/) — Cross-shell prompt

### Terminal

- [Ghostty](https://ghostty.org/) — Terminal emulator
  - Font: Maple Mono NF
  - Theme: Catppuccin Macchiato

### Development

- [Laravel](https://laravel.com/) — PHP framework
- [Lerd](https://lerd.sh/) — Local PHP development environment
- [Symfony CLI](https://symfony.com/download) — Symfony development tools

### System maintenance

- `install-ublue-nvidia` — Prepare dependencies, trusted keys, privileged tools and the rescue environment; plan the initial NVIDIA installation.
- `check-ublue-nvidia` — Check for compatible Fedora kernel and Universal Blue NVIDIA updates and stage verified RPMs.
- `verify-ublue-module` — Verify kernel module signatures against the Universal Blue certificate.
- `update-ublue-nvidia` — Simulate an update, apply a reviewed candidate, or verify the running system.
- GNOME Software user service override — Disable its DKMS plugin to prevent recurring MOK enrollment prompts on Fedora systems using pre-signed Universal Blue NVIDIA kernel modules.

### Security

- [Bitwarden](https://bitwarden.com/) — SSH agent integration on macOS and with the Bitwarden Flatpak in Fedora Bash

## Repository structure

```text
.
├── .chezmoiignore
├── .gitignore
├── docs/
│   └── ublue-nvidia-recovery.md
├── dot_bashrc
├── dot_zshrc
├── dot_config/
│   ├── eza/
│   │   └── theme.yml
│   └── systemd/
│       └── user/
│           └── gnome-software.service.d/
│               └── 90-disable-dkms.conf
├── dot_local/
│   └── bin/
│       ├── executable_check-ublue-nvidia
│       ├── executable_install-ublue-nvidia
│       ├── executable_update-ublue-nvidia
│       └── executable_verify-ublue-module
├── private_Library/
│   └── private_Application Support/
│       └── com.mitchellh.ghostty/
│           └── config.ghostty
├── tools/
│   └── ublue-nvidia-recovery/
│       ├── VALIDATION.md
│       ├── recover-boot.py
│       ├── recover-candidate.py
│       ├── recover-switch.py
│       └── recovery_helpers.py
├── LICENSE
└── README.md
```

The repository follows chezmoi's naming conventions. For example, `dot_zshrc` is deployed as `~/.zshrc`.

Git tracks `docs/` and `tools/` alongside the dotfiles. [`.chezmoiignore`](.chezmoiignore) excludes both directories from deployment, so `chezmoi apply` leaves them in the source directory.

The `private_` prefix controls local filesystem permissions. It does not make files private on GitHub.

## Installation

### 1. Install chezmoi

**macOS (Homebrew)**

```bash
brew install chezmoi
```

**Fedora Linux**

```bash
sudo dnf install chezmoi
```

**Windows (WinGet)**

```powershell
winget install twpayne.chezmoi
```

### 2. Initialize dotfiles

Initialize the source directory and review the proposed changes:

```bash
chezmoi init julienallexandre
chezmoi diff
```

Once you’ve reviewed the diff, run `chezmoi apply`.

> [!IMPORTANT]
> chezmoi manages configuration files, but does not automatically install the applications and shell plugins referenced by them. Install the necessary dependencies before using the configurations.

### Behavior on Fedora

- The eza theme is managed at `~/.config/eza/theme.yml` without requesting private permissions on `~/.config`. In a new Bash session, the `eza` alias enables colors, icons, and a detailed listing.
- `dot_bashrc` manages `~/.bashrc`. Review the diff before applying it on another machine. It uses Starship and the Zed Flatpak, sets `SSH_AUTH_SOCK` to the Bitwarden Flatpak's SSH agent socket, and adds Lerd to `PATH`. Both paths are under `/home/julien`.
- Chezmoi skips `~/.zshrc` on Linux when Zsh is unavailable. If you use Bash, you can still apply the eza theme. If you install Zsh, review `chezmoi diff` again before applying.
- Chezmoi skips the macOS Ghostty directory on Linux. Keep your Fedora Ghostty settings in `~/.config/ghostty/config.ghostty`.

`README.md` and `LICENSE` stay in the source repository.

## Usage

### Open dotfiles in your editor

```bash
zed "$(chezmoi source-path)"
```

**Preview changes**

```bash
chezmoi diff
```

**Apply changes**

```bash
chezmoi apply
```

**Pull the latest changes and review them**

```bash
chezmoi git -- pull --ff-only
chezmoi diff
```

**Add a new configuration file**

```bash
chezmoi add ~/.config/example/config
```

**Update a managed file from its local version**

```bash
chezmoi re-add ~/.zshrc
```

### Universal Blue NVIDIA maintenance

The workflow targets Fedora Workstation 45 x86_64 with DNF5, Secure Boot, SELinux Enforcing and Universal Blue NVIDIA open kernel modules. The apply workflow requires Btrfs, a dedicated `root-ublue-rescue` subvolume, its BLS entry and files under `/boot/ublue-rescue`.

| Script | Purpose |
| --- | --- |
| `install-ublue-nvidia` | Prepare dependencies, trusted keys, privileged tools and rescue; plan initial installation. |
| `check-ublue-nvidia` | Check compatibility and stage authenticated RPMs. |
| `update-ublue-nvidia` | Simulate updates, apply reviewed candidates and verify the running system. |
| `verify-ublue-module` | Verify kernel module signatures against the Universal Blue certificate. |

#### Initial setup (VM only for initial RPM installation)

Run as a regular user; administrative steps request elevation. Review each result before continuing.

```bash
install-ublue-nvidia --dry-run
install-ublue-nvidia --install
install-ublue-nvidia --deploy-tools
install-ublue-nvidia --create-rescue
install-ublue-nvidia --check-rescue
```

Complete any required MOK enrollment and test a real rescue boot before planning the initial transaction. On encrypted systems, ensure local console access and the disk unlock credentials are available.

```bash
install-ublue-nvidia --plan-install
```

`--apply-install` is an experimental, VM-only initial RPM installation path. It requires interactive confirmation. Do not use it to reinstall an existing physical workstation.

#### Daily checks

```bash
check-ublue-nvidia
update-ublue-nvidia --verify
install-ublue-nvidia --check-versionlocks
install-ublue-nvidia --check-rescue
```

The rescue check is structural, not proof of bootability. The version-lock check is static; it does not prove enforcement by every package manager. In a VM without NVIDIA hardware, the updater can verify disk modules but cannot validate GPU operation. The normal checker remains strict about the loaded driver.

#### Update workflow

```bash
check-ublue-nvidia --stage
update-ublue-nvidia --staging PATH --dry-run
```

Replace `PATH` with the printed staging directory. Checker exit code 3 indicates a candidate. The updater defaults to simulation. With no available update, `update-ublue-nvidia --stage-test` can test the current packages; test lots cannot be applied.

The privileged `--apply` workflow requires an explicit real staging directory, interactive confirmation, and reviewed root-owned copies of the updater, verifier and Cosign in `/usr/local/lib/ublue-nvidia`. The first nonempty real update remains unvalidated; test it in a VM before applying it to a physical workstation. Existing kernels are retained, but replacing the generic kmod may leave older regular kernels without an NVIDIA module.

The workflow verifies the signed OCI image, Negativo17 RPM signatures, the generic kmod against authenticated OCI contents, five kernel module signatures and compatibility. It checks pending offline transactions and saves a read-only Btrfs root snapshot, boot and EFI archives, and version locks before an RPM transaction. A persistent `incomplete` marker records unfinished work. A hard interruption can bypass error handling.

#### Recovery after an interrupted update

The [manual recovery guide](docs/ublue-nvidia-recovery.md) describes how to recover the root filesystem from a Btrfs snapshot after an interrupted RPM transaction.

**VM testing only.** The [assisted recovery tools](tools/ublue-nvidia-recovery/) are experimental. The maintenance scripts never invoke them. For VM tests, use a root-owned copy in a root-owned directory. Never run them as root from a user-writable checkout.

- `recover-candidate.py` prepares a replacement root using the test journal and an independent RPM inventory.
- `recover-switch.py` can exchange two Btrfs roots with matching RPM inventories and `fstab`. The Python wrapper still needs a VM test.
- `recover-boot.py` plans or prepares boot and EFI files for review. It does not automatically restore live partitions. The archives are unauthenticated.

#### Validation status (2026-12-15)

- Validated: fresh VM installation, ordinary DNF5 and GNOME Software offline updates, version-lock solver behavior with a controlled test package, staging and empty update simulation, real partial RPM interruption, rescue boot and manual root recovery without a hypervisor rollback.
- Validated on a physical RTX 3070: script deployment, signed modules, loaded driver, checker and updater verification.
- Validated on encrypted physical hardware: dedicated rescue boot with LUKS, Secure Boot and SELinux Enforcing, return to the normal root, signed NVIDIA modules, and unchanged rescue file hashes.
- Fortnite runs with the Vulkan extension workaround `VKD3D_DISABLE_EXTENSIONS=VK_NV_raw_access_chains`; this is not a general GPU stability guarantee.
- Pending: a real nonempty update candidate.
- [Assisted recovery tests](tools/ublue-nvidia-recovery/VALIDATION.md) covered atomic Btrfs root exchange, full boot and EFI archive extraction on isolated filesystems, targeted restoration on live VM partitions followed by a successful boot, and isolated LUKS2 recovery in a BIOS VM.
- Automatic rollback is unavailable. Full reconstruction of damaged live boot and EFI partitions, interruption during recovery, and complete encrypted-root recovery with UEFI and Secure Boot remain unvalidated.

### Publishing changes

The chezmoi source directory is also a Git repository.

```bash
chezmoi cd
git add .
git commit -m "Update dotfiles"
git push
```

## Security

This is a public repository.

No passwords, private SSH keys, API tokens, or other sensitive credentials should be committed.

Machine-specific configurations and secrets should be managed separately when needed.

## License

Distributed under the [MIT License](LICENSE).

Copyright © 2026 Julien Allexandre.
