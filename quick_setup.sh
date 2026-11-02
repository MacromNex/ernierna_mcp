#!/bin/bash
# Quick setup script for ERNIE-RNA MCP
# RNA analysis using ERNIE-RNA models - Extract embeddings, predict secondary structure

set -euo pipefail
cd "$(dirname "$0")"

echo "Setting up ERNIE-RNA MCP..."

FETCH_CHECKPOINTS=0
if [ "$#" -gt 1 ]; then
    echo "Usage: bash quick_setup.sh [--with-checkpoints]" >&2
    exit 2
fi
if [ "$#" -eq 1 ]; then
    if [ "$1" != "--with-checkpoints" ]; then
        echo "Unknown option: $1" >&2
        exit 2
    fi
    FETCH_CHECKPOINTS=1
fi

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

# Materialize the pinned upstream checkout when the ignored runtime symlink is absent.
if [ ! -f repo/ERNIE-RNA/environment.yml ]; then
    if ! python3 scripts/bootstrap_assets.py upstream; then
        echo "Warning: could not bootstrap the pinned upstream repository."
    fi
fi

if [ "$FETCH_CHECKPOINTS" = "1" ]; then
    ./env/bin/python scripts/bootstrap_assets.py checkpoints --core
fi

# The real model path needs torch and the upstream fairseq environment.
if [ ! -x ./env_py39/bin/python ]; then
    if [ -f repo/ERNIE-RNA/environment.yml ] && command -v mamba >/dev/null 2>&1; then
        if ! mamba env create -f repo/ERNIE-RNA/environment.yml -p ./env_py39 -y; then
            echo "Warning: mamba could not create ./env_py39; continuing in mock-only mode."
        fi
    elif [ -f repo/ERNIE-RNA/environment.yml ] && command -v conda >/dev/null 2>&1; then
        if ! conda env create -f repo/ERNIE-RNA/environment.yml -p ./env_py39 -y; then
            echo "Warning: conda could not create ./env_py39; continuing in mock-only mode."
        fi
    else
        echo "Warning: upstream environment or mamba/conda unavailable; ./env_py39 was not created."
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
