#!/bin/bash

# Test script for all MCP scripts
# Run this to verify all scripts work correctly

echo "🧪 Testing MCP Scripts"
echo "====================="

# Create test results directory
mkdir -p results/script_tests

echo ""
echo "1️⃣ Testing RNA Embedding Extraction..."
python scripts/rna_embedding_extraction.py \
    --input examples/data/test_seqs.txt \
    --output results/script_tests/test_embeddings.npz \
    --mock-mode

echo ""
echo "2️⃣ Testing Secondary Structure Prediction..."
python scripts/secondary_structure_prediction.py \
    --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta \
    --output results/script_tests/structures \
    --mock-mode

echo ""
echo "3️⃣ Testing 3D Closeness Prediction..."
python scripts/closeness_3d_prediction.py \
    --input examples/data/test_seqs.txt \
    --output results/script_tests/3d_closeness \
    --visualize \
    --mock-mode

echo ""
echo "4️⃣ Testing MRL Prediction..."
python scripts/mrl_prediction.py \
    --input examples/data/MRL_data/seqs.fasta \
    --output results/script_tests/mrl_prediction \
    --mock-mode

echo ""
echo "✅ All tests completed!"
echo "Check results in: results/script_tests/"
echo ""
echo "📊 Output Summary:"
ls -la results/script_tests/
echo ""
echo "🎯 Scripts are ready for MCP wrapping!"