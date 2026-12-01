#!/bin/bash
# Uninstaller entry point. Pass --purge to also delete ~/.tlauncher game data.
set -euo pipefail

REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
exec "$REPO_DIR/bin/omarchy-remove-gaming-tlauncher" "$@"
