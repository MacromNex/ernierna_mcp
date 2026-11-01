#!/usr/bin/env python3
"""
Use Case 1: RNA Sequence Embedding Extraction
==============================================

This script demonstrates how to extract RNA embeddings using ERNIE-RNA.
This is useful for downstream tasks like RNA function prediction and
structure analysis.

Usage:
    python examples/use_case_1_rna_embedding.py --input examples/data/test_seqs.txt --device cpu

Features extracted:
- CLS token embeddings (sequence-level representations)
- Token-level embeddings (position-specific representations)
- Attention maps (structural relationship information)
"""

import os
import sys
import argparse
import torch
import numpy as np

# Add the repo source to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../repo/ERNIE-RNA'))

from src.ernie_rna.tasks.ernie_rna import *
from src.ernie_rna.models.ernie_rna import *
from src.ernie_rna.criterions.ernie_rna import *
from src.utils import ErnieRNAOnestage, read_text_file, load_pretrained_ernierna, prepare_input_for_ernierna


def seq_to_index(sequences):
    """
    Convert RNA sequences to numerical indices for model input.

    Args:
        sequences (list): List of RNA sequences as strings

    Returns:
        tuple: (rna_index array, sequence lengths)
    """
    rna_len_lst = [len(ss) for ss in sequences]
    max_len = max(rna_len_lst)
    assert max_len <= 1022, f"Maximum sequence length is 1022, got {max_len}"

    seq_nums = len(rna_len_lst)
    rna_index = np.ones((seq_nums, max_len + 2))

    for i in range(seq_nums):
        for j in range(rna_len_lst[i]):
            if sequences[i][j] in set("Aa"):
                rna_index[i][j+1] = 5
            elif sequences[i][j] in set("Cc"):
                rna_index[i][j+1] = 7
            elif sequences[i][j] in set("Gg"):
                rna_index[i][j+1] = 4
            elif sequences[i][j] in set('TUtu'):
                rna_index[i][j+1] = 6
            else:
                rna_index[i][j+1] = 3
        rna_index[i][rna_len_lst[i]+1] = 2  # add 'eos' token

    rna_index[:,0] = 0  # add 'cls' token
    return rna_index, rna_len_lst


def extract_rna_embeddings(sequences, device='cpu', checkpoint_path='./checkpoint/ERNIE-RNA_checkpoint/'):
    """
    Extract RNA embeddings using ERNIE-RNA model.

    Args:
        sequences (list): RNA sequences
        device (str): Computing device ('cpu' or 'cuda:0')
        checkpoint_path (str): Path to model checkpoint

    Returns:
        dict: Dictionary containing extracted features
    """
    print(f"Processing {len(sequences)} RNA sequences...")
    print(f"Using device: {device}")

    # Convert sequences to indices
    rna_index, rna_len_lst = seq_to_index(sequences)

    # Load pretrained model
    print("Loading ERNIE-RNA pretrained model...")
    model_path = os.path.join(checkpoint_path, 'ERNIE-RNA_pretrain.pt')

    # Check if model file exists
    if not os.path.exists(model_path):
        print(f"Warning: Checkpoint not found at {model_path}")
        print("Please download the ERNIE-RNA pretrained model first.")
        print("See README.md for download instructions.")
        print()
        print("Creating mock embeddings to demonstrate workflow...")

        # Create mock embeddings for demonstration
        num_seqs = len(sequences)
        max_len = max(len(seq) for seq in sequences)
        embedding_dim = 768  # Typical BERT-like embedding dimension

        mock_results = {
            'cls_embeddings': np.random.randn(num_seqs, embedding_dim),
            'token_embeddings': np.random.randn(num_seqs, max_len + 2, embedding_dim),
            'attention_maps': np.random.rand(num_seqs, 12, max_len + 2, max_len + 2),  # 12 heads
            'sequence_lengths': [len(seq) for seq in sequences]
        }

        return mock_results

    try:
        # Use the correct function signature
        arg_overrides = {'device': device}
        model = load_pretrained_ernierna(model_path, arg_overrides)
        model.eval()
    except Exception as e:
        print(f"Error loading model: {e}")
        return None

    # Prepare input
    rna_input = torch.tensor(rna_index, dtype=torch.long)
    if device.startswith('cuda'):
        rna_input = rna_input.cuda()

    # Extract features
    print("Extracting features...")
    with torch.no_grad():
        features = model(rna_input, features_only=True, return_all_hiddens=True)

        # Get different types of embeddings
        cls_embeddings = features['encoder_out'][0][0, :, :]  # CLS token embeddings
        token_embeddings = features['encoder_out'][0][1:, :, :]  # Token-level embeddings
        attention_maps = features.get('encoder_attention', None)  # Attention maps

    results = {
        'cls_embeddings': cls_embeddings.cpu().numpy(),
        'token_embeddings': token_embeddings.cpu().numpy(),
        'attention_maps': attention_maps.cpu().numpy() if attention_maps is not None else None,
        'sequence_lengths': rna_len_lst,
        'sequences': sequences
    }

    print("Feature extraction completed successfully!")
    return results


def main():
    parser = argparse.ArgumentParser(description='Extract RNA embeddings using ERNIE-RNA')
    parser.add_argument('--input', type=str, default='examples/data/test_seqs.txt',
                        help='Input file containing RNA sequences (one per line)')
    parser.add_argument('--output', type=str, default='rna_embeddings.npz',
                        help='Output file to save embeddings')
    parser.add_argument('--device', type=str, default='cpu',
                        help='Device to use (cpu or cuda:0)')
    parser.add_argument('--checkpoint', type=str, default='./checkpoint/ERNIE-RNA_checkpoint/',
                        help='Path to ERNIE-RNA checkpoint directory')

    args = parser.parse_args()
    input_path = os.path.abspath(args.input)
    output_path = os.path.abspath(args.output)
    checkpoint_path = os.path.abspath(args.checkpoint)

    # Read input sequences
    print(f"Reading RNA sequences from: {input_path}")
    try:
        with open(input_path, 'r') as f:
            sequences = [line.strip() for line in f if line.strip()]
        print(f"Loaded {len(sequences)} sequences")
    except FileNotFoundError:
        print(f"Error: Input file {input_path} not found")
        return 1

    # Extract embeddings
    results = extract_rna_embeddings(sequences, args.device, checkpoint_path)
    if results is None:
        print("Error: RNA embedding extraction failed")
        return 1

    # Save results
    print(f"Saving embeddings to: {output_path}")
    np.savez(output_path, **results)

    # Print summary
    print("\n=== Embedding Summary ===")
    print(f"CLS embeddings shape: {results['cls_embeddings'].shape}")
    print(f"Token embeddings shape: {results['token_embeddings'].shape}")
    if results['attention_maps'] is not None:
        print(f"Attention maps shape: {results['attention_maps'].shape}")

    print(f"\nSequence details:")
    for i, seq in enumerate(sequences):
        print(f"  Sequence {i+1}: Length {len(seq)}")
        print(f"    {seq[:50]}{'...' if len(seq) > 50 else ''}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
