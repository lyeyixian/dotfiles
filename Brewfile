# Brewfile — Homebrew tools, apps, and fonts.
# Install everything at once with:  brew bundle --file ~/.dotfiles/Brewfile
# Lists only top-level installs (`brew leaves`), not their dependencies.

# CLI tools
brew "stow"       # symlink manager that wires these packages into $HOME
brew "git"
brew "mise"       # installs the tool versions locked in mise/.config/mise
brew "tmux"
brew "neovim"
brew "gh"         # GitHub CLI
brew "docker"     # docker CLI
brew "httpie"     # human-friendly HTTP client
brew "uv"         # Python package / project manager
brew "pnpm"       # fast, disk-efficient Node package manager
brew "tree"       # directory tree viewer
brew "flyctl"     # fly.io CLI

# Applications
cask "iterm2"
cask "visual-studio-code"
cask "brave-browser"
cask "claude"
cask "claude-code@latest"
cask "docker-desktop"
cask "linearmouse"
cask "bettercmdtab"
cask "rectangle"    # window manager via keyboard shortcuts / snap areas
cask "wispr-flow"   # voice-to-text dictation
cask "obsidian"
cask "spotify"
cask "telegram"
cask "whatsapp"
cask "dotnet-sdk"
cask "microsoft/aspire/aspire", trusted: true  # .NET Aspire CLI

# Fonts — Nerd Font supplies the glyphs used by Powerlevel10k, LazyVim and the
# tmux status bar. Without it those icons render as "?" or boxes.
# After installing, set your terminal font to "MesloLGS Nerd Font Mono".
cask "font-meslo-lg-nerd-font"
