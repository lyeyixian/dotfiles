#!/usr/bin/env bash
# Set up these dotfiles on a Mac. Safe to run again.
#
# Runs the scripts in scripts/macos and scripts/common in order. Each of them also
# works on its own, so run one directly when you only want that tool:
#   ~/.dotfiles/scripts/common/nvim.sh
#
# Needs Homebrew first. SKIP_BREW=1 skips the Brewfile step.
set -euo pipefail
scripts="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scripts"

[ -n "${SKIP_BREW:-}" ] || "$scripts/macos/brew.sh"
"$scripts/common/node.sh"
"$scripts/common/git.sh"
"$scripts/common/mise.sh"
"$scripts/common/tmux.sh"
"$scripts/common/nvim.sh"
"$scripts/common/claude.sh"
"$scripts/common/skills.sh"
"$scripts/common/zsh.sh"
"$scripts/macos/extras.sh"

printf '\n\033[1;34m==> done\033[0m\nOpen a new terminal window. iTerm2 font and colors are still manual, see the README.\n'
