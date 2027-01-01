#!/usr/bin/env bash
# Link the mise package and install Betterleaks at the version in its lock file.
. "$(dirname "${BASH_SOURCE[0]}")/../helper/lib.sh"

step "link mise"
# Without this folder Stow links ~/.config or ~/.config/mise as a whole, and
# whatever another program writes there lands in this repo.
mkdir -p "$HOME/.config/mise"
link mise .config/mise/config.toml .config/mise/mise.lock

step "betterleaks"
# -C keeps the config of the folder this runs from out of the install.
mise -C "$HOME/.config/mise" install betterleaks
