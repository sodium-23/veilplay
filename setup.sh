#!/bin/bash
set -e

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Setting up veilplay in $APP_DIR..."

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

# 4. Detect user's shell and add 'mp' alias to the right config file
USER_SHELL="$(basename "${SHELL:-bash}")"
ALIAS_LINE="alias mp=\"$APP_DIR/venv/bin/python3 $APP_DIR/mp_tui.py\""

case "$USER_SHELL" in
    bash)
        RC_FILE="$HOME/.bashrc"
        SOURCE_CMD="source ~/.bashrc"
        ;;
    zsh)
        RC_FILE="$HOME/.zshrc"
        SOURCE_CMD="source ~/.zshrc"
        ;;
    fish)
        RC_FILE="$HOME/.config/fish/config.fish"
        ALIAS_LINE="alias mp '$APP_DIR/venv/bin/python3 $APP_DIR/mp_tui.py'"
        SOURCE_CMD="source ~/.config/fish/config.fish"
        mkdir -p "$(dirname "$RC_FILE")"
        ;;
    *)
        RC_FILE=""
        SOURCE_CMD=""
        ;;
esac

if [ -n "$RC_FILE" ]; then
    touch "$RC_FILE"
    if grep -q "alias mp=" "$RC_FILE" || grep -q "alias mp " "$RC_FILE"; then
        echo "An 'mp' alias already exists in $RC_FILE. Skipping alias setup."
    else
        echo "$ALIAS_LINE" >> "$RC_FILE"
        echo "Detected $USER_SHELL — added 'mp' alias to $RC_FILE."
    fi
    echo ""
    echo "Setup complete! Run this to activate 'mp' now (or open a new terminal):"
    echo "  $SOURCE_CMD"
else
    echo ""
    echo "Setup complete! Could not auto-configure shell ($USER_SHELL)."
    echo "Add this line manually to your shell config:"
    echo "  $ALIAS_LINE"
fi
