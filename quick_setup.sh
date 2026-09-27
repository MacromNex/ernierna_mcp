#!/bin/bash
# Quick setup script for ERNIE-RNA MCP
# RNA analysis using ERNIE-RNA models - Extract embeddings, predict secondary structure

set -e
cd "$(dirname "$0")"

echo "Setting up ERNIE-RNA MCP..."

# Create conda/mamba environment with Python 3.10
(command -v mamba >/dev/null 2>&1 && mamba env create -p ./env python=3.10 -y) || \
(command -v conda >/dev/null 2>&1 && conda env create -p ./env python=3.10 -y) || \
(echo "Warning: Neither mamba nor conda found, creating venv instead" && python3 -m venv ./env)

# Install MCP dependencies
./env/bin/pip install --ignore-installed fastmcp

echo "Setup complete for ERNIE-RNA MCP!"
echo "To activate: conda activate ./env"
