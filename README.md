# Dotfiles

My personal dotfiles, managed with [chezmoi](https://www.chezmoi.io/) and version-controlled with Git.

This repository contains my configuration files, preferences, and development environment settings.

The goal is to maintain a clean, reproducible, and easy-to-manage setup across **macOS, Linux (Fedora), and Windows**.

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

### Security

- [Bitwarden](https://bitwarden.com/) — SSH agent integration on macOS

## Repository structure

```text
.
├── .chezmoiignore
├── .gitignore
├── dot_bashrc
├── dot_zshrc
├── dot_config/
│   └── eza/
│       └── theme.yml
├── private_Library/
│   └── private_Application Support/
│       └── com.mitchellh.ghostty/
│           └── config.ghostty
├── LICENSE
└── README.md
```

The repository follows chezmoi's naming conventions. For example, `dot_zshrc` is deployed as `~/.zshrc`.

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
- `dot_bashrc` manages `~/.bashrc`. Review the diff before applying it on another machine. It uses Starship, the Zed Flatpak, and Bitwarden and Lerd paths under `/home/julien`.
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
