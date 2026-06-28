#!/usr/bin/env bash
# uninstall.sh — streaming-buddy CLI uninstaller
# Usage: bash uninstall.sh
set -euo pipefail

CONFIG_DIR="${HOME}/.config/streaming-buddy"
BIN_DIR="${HOME}/.local/bin"
SB_LINK="${BIN_DIR}/sb"
BACKUP_DIR="${HOME}/.config/streaming-buddy.bak.$(date +%Y%m%d%H%M%S)"

echo "==> Uninstalling streaming-buddy CLI..."

# 1. Backup config directory
if [ -d "${CONFIG_DIR}" ]; then
    mv "${CONFIG_DIR}" "${BACKUP_DIR}"
    echo "    Backed up ${CONFIG_DIR} -> ${BACKUP_DIR}"
else
    echo "    ${CONFIG_DIR} not found, skipping backup"
fi

# 2. Remove symlink
if [ -L "${SB_LINK}" ] || [ -f "${SB_LINK}" ]; then
    rm -f "${SB_LINK}"
    echo "    Removed ${SB_LINK}"
else
    echo "    ${SB_LINK} not found, skipping"
fi

echo ""
echo "==> Uninstall complete."
echo "    Your config backup is at: ${BACKUP_DIR}"
