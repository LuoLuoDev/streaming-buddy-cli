#!/usr/bin/env bash
# install.sh — streaming-buddy CLI one-line installer
# Usage: curl -fsSL <url>/install.sh | bash
set -euo pipefail

# Python 3.9+ version check
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || {
    echo "ERROR: Python 3.9+ is required"
    exit 1
}

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CONFIG_DIR="${HOME}/.config/streaming-buddy"
BIN_DIR="${HOME}/.local/bin"
SB_SRC="${SCRIPT_DIR}/sb.py"
SB_LINK="${BIN_DIR}/sb"

echo "==> Installing streaming-buddy CLI..."

# 1. Create config directory
mkdir -p "${CONFIG_DIR}"
echo "    Created ${CONFIG_DIR}"

# 2. Copy config template if no existing config
if [ ! -f "${CONFIG_DIR}/config.json" ]; then
    cp "${SCRIPT_DIR}/config.example.json" "${CONFIG_DIR}/config.json"
    chmod 600 "${CONFIG_DIR}/config.json"
    echo "    Created ${CONFIG_DIR}/config.json (edit to set api_key)"
else
    echo "    ${CONFIG_DIR}/config.json already exists, skipping"
fi

# 3. Create ~/.local/bin if it doesn't exist
mkdir -p "${BIN_DIR}"

# 4. Create symlink (or copy if symlink not possible)
if [ -f "${SB_SRC}" ]; then
    if command -v ln &>/dev/null; then
        ln -sf "${SB_SRC}" "${SB_LINK}"
        echo "    Linked ${SB_LINK} -> ${SB_SRC}"
    else
        cp "${SB_SRC}" "${SB_LINK}"
        chmod +x "${SB_LINK}"
        echo "    Copied sb.py to ${SB_LINK}"
    fi
else
    echo "    WARNING: sb.py not found at ${SB_SRC}, skipping symlink"
fi

# 5. Check PATH
if [[ ":${PATH}:" != *":${BIN_DIR}:"* ]]; then
    echo ""
    echo "==> NOTE: Add ${BIN_DIR} to your PATH:"
    echo "    export PATH=\"${BIN_DIR}:\$PATH\""
    echo "    (add this line to ~/.bashrc, ~/.zshrc, or equivalent)"
fi

echo ""
echo "==> Installation complete!"
echo "    Test with: python3 ${SB_SRC} help"
if [ -f "${SB_LINK}" ]; then
    echo "    Or:        sb help"
fi
