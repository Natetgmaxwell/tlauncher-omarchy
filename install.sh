#!/bin/bash
# Installer entry point: installs TLauncher into ~/.local (no sudo).
set -euo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$REPO_DIR/bin/omarchy-install-gaming-tlauncher" "$@"
