#!/bin/bash
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Setting up mp-tui in $APP_DIR..."

# 1. Check for python3
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 is not installed."
    exit 1
fi

# 2. Create virtual environment
if [ ! -d "$APP_DIR/venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv "$APP_DIR/venv" || {
        echo "Failed to create venv. Try: sudo apt install python3-venv"
        exit 1
    }
fi

# 3. Install dependencies
echo "Installing dependencies..."
"$APP_DIR/venv/bin/pip" install --upgrade pip > /dev/null
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt"

# 4. Add 'mp' alias to ~/.bashrc if not already present
ALIAS_LINE="alias mp=\"$APP_DIR/venv/bin/python3 $APP_DIR/mp_tui.py\""
if [ -f "$HOME/.bashrc" ]; then
    if grep -q "alias mp=" "$HOME/.bashrc"; then
        echo "An 'mp' alias already exists in ~/.bashrc. Skipping alias setup."
    else
        echo "$ALIAS_LINE" >> "$HOME/.bashrc"
        echo "Added 'mp' alias to ~/.bashrc."
    fi
fi

echo ""
echo "Setup complete! Run 'source ~/.bashrc' (or open a new terminal) and type 'mp' to launch."
