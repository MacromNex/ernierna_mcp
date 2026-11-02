#!/bin/bash

# Test script for all MCP scripts
# Run this to verify all scripts work correctly

set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
PYTHON="${PYTHON:-$ROOT/env/bin/python}"
cd "$ROOT"

if [ ! -x "$PYTHON" ]; then
    echo "Python interpreter not found: $PYTHON" >&2
    exit 1
fi

echo "🧪 Testing MCP Scripts"
echo "====================="

# Create test results directory
mkdir -p results/script_tests

echo ""
echo "1️⃣ Testing RNA Embedding Extraction..."
"$PYTHON" scripts/rna_embedding_extraction.py \
    --input examples/data/test_seqs.txt \
    --output results/script_tests/test_embeddings.npz \
    --mock-mode

echo ""
echo "2️⃣ Testing Secondary Structure Prediction..."
"$PYTHON" scripts/secondary_structure_prediction.py \
    --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta \
    --output results/script_tests/structures \
    --mock-mode

echo ""
echo "3️⃣ Testing 3D Closeness Prediction..."
"$PYTHON" scripts/closeness_3d_prediction.py \
    --input examples/data/test_seqs.txt \
    --output results/script_tests/3d_closeness \
    --visualize \
    --mock-mode

echo ""
echo "4️⃣ Testing MRL Prediction..."
"$PYTHON" scripts/mrl_prediction.py \
    --input examples/data/MRL_data/seqs.fasta \
    --output results/script_tests/mrl_prediction \
    --mock-mode

echo ""
echo "📊 Output Summary:"
ls -la results/script_tests/

test -f results/script_tests/test_embeddings.npz
test -f results/script_tests/structures/test_seq_1_finetune_prediction.ct
test -f results/script_tests/3d_closeness/sequence_1_3d_closeness.npy
test -f results/script_tests/mrl_prediction/mrl_predictions.csv

echo ""
echo "✅ All tests completed and output assertions passed!"
echo "Check results in: results/script_tests/"
echo "🎯 Scripts are ready for MCP wrapping!"
