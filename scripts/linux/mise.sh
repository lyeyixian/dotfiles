#!/usr/bin/env bash
# Install mise into ~/.local/bin with its own installer. No sudo, no shell
# activation. A Mac gets mise from the Brewfile instead.
. "$(dirname "${BASH_SOURCE[0]}")/../helper/lib.sh"

# At least 7 days old when picked, and not below min_version in config.toml.
MISE_VERSION=v2026.12.18

step "mise $MISE_VERSION"
# The installer from the release, not https://mise.run, which changes with each
# release. It checks the download against that release's SHASUMS256.txt.
installer="$(curl -fsSL "https://github.com/jdx/mise/releases/download/$MISE_VERSION/install.sh")"
MISE_VERSION="$MISE_VERSION" MISE_INSTALL_SKIP_IF_EXISTS=1 MISE_INSTALL_HELP=0 sh -c "$installer"
