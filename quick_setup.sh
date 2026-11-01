#!/bin/bash
# Quick setup script for ERNIE-RNA MCP
# RNA analysis using ERNIE-RNA models - Extract embeddings, predict secondary structure

set -euo pipefail
cd "$(dirname "$0")"

echo "Setting up ERNIE-RNA MCP..."

# Create conda/mamba environment with Python 3.10
(command -v mamba >/dev/null 2>&1 && mamba create -p ./env python=3.10 -y) || \
(command -v conda >/dev/null 2>&1 && conda create -p ./env python=3.10 -y) || \
(echo "Warning: Neither mamba nor conda found, creating venv instead" && python3 -m venv ./env)

# Install the exact control-plane dependency set used by the audit.
if [ ! -f ./requirements.lock ]; then
    echo "Missing requirements.lock" >&2
    exit 1
fi
./env/bin/pip install -r ./requirements.lock

# The real model path needs torch and the upstream fairseq environment.
if ! ./env/bin/python -c "import torch" >/dev/null 2>&1; then
    echo "Warning: torch is not installed in ./env."
    echo "Mock mode will work; real embedding requires the legacy model environment."
fi

echo "Setup complete for ERNIE-RNA MCP!"
echo "To activate: conda activate ./env"
