#!/usr/bin/env bash
# Set up these dotfiles on a Debian or Ubuntu machine. Safe to run again.
#
# Runs the scripts in scripts/linux and scripts/common in order. Each of them also
# works on its own, so run one directly when you only want that tool:
#   ~/.dotfiles/scripts/common/nvim.sh
#
# apt and chsh ask for your password. SKIP_APT=1 skips the apt step.
set -euo pipefail
scripts="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/scripts"

[ -n "${SKIP_APT:-}" ] || "$scripts/linux/apt.sh"
"$scripts/common/node.sh"
"$scripts/common/git.sh"
"$scripts/linux/git-editor.sh"
"$scripts/linux/mise.sh"
"$scripts/common/mise.sh"
"$scripts/common/tmux.sh"
"$scripts/common/nvim.sh"
"$scripts/common/claude.sh"
"$scripts/common/skills.sh"
"$scripts/common/zsh.sh"
"$scripts/linux/login-shell.sh"

printf '\n\033[1;34m==> done\033[0m\nLog out and back in for zsh to take over.\n'
