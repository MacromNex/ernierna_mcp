#!/bin/bash

# Resolve paths relative to this script so the server runs from any clone location
DIR="$(cd "$(dirname "$0")" && pwd)"

# Set environment variables for MCP server
export PYTHONPATH="$DIR:$PYTHONPATH"
cd "$DIR"

# Run the server with the interpreter created by quick_setup.sh.
if [ -x "$DIR/env/bin/python" ]; then
    exec "$DIR/env/bin/python" "$DIR/src/server.py"
else
    echo "Environment not found: $DIR/env" >&2
    echo "Run: bash $DIR/quick_setup.sh" >&2
    exit 1
fi
