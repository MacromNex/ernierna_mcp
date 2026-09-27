#!/bin/bash

# Resolve paths relative to this script so the server runs from any clone location
DIR="$(cd "$(dirname "$0")" && pwd)"

# Set environment variables for MCP server
export PYTHONPATH="$DIR:$PYTHONPATH"
cd "$DIR"

# Run the server
exec "$DIR/env/bin/python3.10" "$DIR/src/server.py"
