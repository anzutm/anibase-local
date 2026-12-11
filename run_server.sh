#!/usr/bin/env bash
set -e
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

if [ ! -f ".venv/bin/python" ]; then
    SETUP_SCRIPT="$PROJECT_ROOT/scripts/setup_dev.sh"
    [ -f "$SETUP_SCRIPT" ] || SETUP_SCRIPT="$PROJECT_ROOT/setup_dev.sh"
    echo "Virtual environment not detected. Running $SETUP_SCRIPT..."
    chmod +x "$SETUP_SCRIPT"
    "$SETUP_SCRIPT"
fi

source .venv/bin/activate
export PATH="$PROJECT_ROOT/tools:$PATH"
python main.py "$@"
