#!/bin/bash

# Resolve paths relative to this script so the server runs from any clone location
DIR="$(cd "$(dirname "$0")" && pwd)"

# Set environment variables for MCP server
export PYTHONPATH="$DIR:$PYTHONPATH"
cd "$DIR"

# Real-model scripts run in the legacy Python 3.9 environment when available.
if [ -n "${ERNIERNA_MODEL_PYTHON:-}" ] && [ ! -x "$ERNIERNA_MODEL_PYTHON" ]; then
    echo "Warning: ignoring missing ERNIERNA_MODEL_PYTHON=$ERNIERNA_MODEL_PYTHON" >&2
    unset ERNIERNA_MODEL_PYTHON
fi
if [ -n "${ERNIERNA_JOB_PYTHON:-}" ] && [ ! -x "$ERNIERNA_JOB_PYTHON" ]; then
    echo "Warning: ignoring missing ERNIERNA_JOB_PYTHON=$ERNIERNA_JOB_PYTHON" >&2
    unset ERNIERNA_JOB_PYTHON
fi
if [ -z "${ERNIERNA_MODEL_PYTHON:-}" ] && [ -x "$DIR/env_py39/bin/python" ]; then
    export ERNIERNA_MODEL_PYTHON="$DIR/env_py39/bin/python"
fi
if [ -n "${ERNIERNA_MODEL_PYTHON:-}" ]; then
    export ERNIERNA_JOB_PYTHON="${ERNIERNA_JOB_PYTHON:-$ERNIERNA_MODEL_PYTHON}"
fi

# Run the server with the interpreter created by quick_setup.sh.
if [ -x "$DIR/env/bin/python" ]; then
    exec "$DIR/env/bin/python" "$DIR/src/server.py"
else
    echo "Environment not found: $DIR/env" >&2
    echo "Run: bash $DIR/quick_setup.sh" >&2
    exit 1
fi
