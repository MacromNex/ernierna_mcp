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
if [ ! -x ./env_py39/bin/python ]; then
    if command -v mamba >/dev/null 2>&1; then
        mamba env create -f repo/ERNIE-RNA/environment.yml -p ./env_py39 -y
    elif command -v conda >/dev/null 2>&1; then
        conda env create -f repo/ERNIE-RNA/environment.yml -p ./env_py39 -y
    else
        echo "Warning: mamba/conda not found; ./env_py39 was not created."
    fi
fi

if [ -x ./env_py39/bin/python ]; then
    if ./env_py39/bin/python -c "import torch, fairseq" >/dev/null 2>&1; then
        echo "Legacy real-model environment ready: ./env_py39"
    else
        echo "Warning: ./env_py39 exists but lacks torch/fairseq."
    fi
else
    echo "Mock mode will work, but real-model calls require ./env_py39"
    echo "or an explicit ERNIERNA_MODEL_PYTHON/ERNIERNA_JOB_PYTHON pair."
fi

echo "Setup complete for the ERNIE-RNA MCP control plane!"
echo "To activate: conda activate ./env"
