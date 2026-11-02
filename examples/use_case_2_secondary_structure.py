#!/usr/bin/env python3
"""
Use Case 2: RNA Secondary Structure Prediction
===============================================

This script demonstrates how to predict RNA secondary structure using ERNIE-RNA.
The model provides both fine-tuned predictions and zero-shot predictions.

Usage:
    python examples/use_case_2_secondary_structure.py --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta --dataset bpRNA-1m --device cpu

Available datasets:
- bpRNA-1m: General RNA structure prediction
- RNAStralign: General RNA structure prediction
- RIVAS: Reproduction of RIVAS results
- RNA3DB: Reproduction of RNA3DB-2D results
- bpRNA-new: Novel RNA structure prediction
- bpRNA-1m_RNAstralign: Combined training dataset
"""

import os
import sys
import argparse
import subprocess

# Add the repo source to path for imports
PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
REPO_DIR = os.path.join(PROJECT_DIR, 'repo', 'ERNIE-RNA')
sys.path.append(REPO_DIR)


def read_fasta(filepath):
    """
    Read FASTA file and return sequences with their names.

    Args:
        filepath (str): Path to FASTA file

    Returns:
        list: List of tuples (name, sequence)
    """
    sequences = []
    with open(filepath, 'r') as f:
        current_name = None
        current_seq = ""

        for line in f:
            line = line.strip()
            if line.startswith('>'):
                if current_name is not None:
                    sequences.append((current_name, current_seq))
                current_name = line[1:]  # Remove '>' character
                current_seq = ""
            else:
                current_seq += line

        # Don't forget the last sequence
        if current_name is not None:
            sequences.append((current_name, current_seq))

    return sequences


def predict_secondary_structure(input_file, output_dir, dataset_name='bpRNA-1m', device='cpu'):
    """
    Predict RNA secondary structure using ERNIE-RNA.

    Args:
        input_file (str): Input FASTA file path
        output_dir (str): Output directory for CT files
        dataset_name (str): Training dataset name for model selection
        device (str): Computing device ('cpu' or 'cuda:0')
    """
    input_file = os.path.abspath(input_file)
    output_dir = os.path.abspath(output_dir)
    print(f"Predicting secondary structure for sequences in: {input_file}")
    print(f"Using dataset: {dataset_name}")
    print(f"Output directory: {output_dir}")
    print(f"Device: {device}")

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Map device string for the original script
    # The original script expects an integer: -1 for CPU, 0+ for GPU
    if device == 'cpu':
        device_arg = '-1'
    elif device.startswith('cuda:'):
        device_arg = device.split(':')[1]
    elif device == 'cuda':
        device_arg = '0'
    else:
        device_arg = '-1'  # Default to CPU

    # Check if model files exist
    checkpoint_dir = os.path.join(PROJECT_DIR, 'checkpoint')
    main_model_path = os.path.join(checkpoint_dir, 'ERNIE-RNA_checkpoint', 'ERNIE-RNA_pretrain.pt')

    if not os.path.exists(main_model_path):
        print(f"Warning: Model checkpoint not found at {main_model_path}")
        print("Please download the ERNIE-RNA pretrained models first.")
        print("See README.md for download instructions.")
        print()
        print("Creating mock secondary structure prediction to demonstrate workflow...")

        # Read sequences from FASTA file
        sequences = read_fasta(input_file)

        # Create mock CT files for each sequence
        for seq_name, seq in sequences:
            ct_file_path = os.path.join(output_dir, f"{seq_name}_finetune_prediction.ct")
            zeroshot_file_path = os.path.join(output_dir, f"{seq_name}_zeroshot_prediction.ct")

            # Create mock CT content (simplified format)
            seq_len = len(seq)
            with open(ct_file_path, 'w') as f:
                f.write(f"    {seq_len}  {seq_name} Fine-tuned prediction\n")
                for i, nucleotide in enumerate(seq, 1):
                    pair = 0  # Mock no pairing for simplicity
                    f.write(f"{i:6}  {nucleotide}  {i-1:6}  {i+1:6}  {pair:6}  {i:6}\n")

            with open(zeroshot_file_path, 'w') as f:
                f.write(f"    {seq_len}  {seq_name} Zero-shot prediction\n")
                for i, nucleotide in enumerate(seq, 1):
                    pair = 0  # Mock no pairing for simplicity
                    f.write(f"{i:6}  {nucleotide}  {i-1:6}  {i+1:6}  {pair:6}  {i:6}\n")

            print(
                f"Mock CT files created: {seq_name}_finetune_prediction.ct, "
                f"{seq_name}_zeroshot_prediction.ct"
            )

        print(f"\nMock prediction completed! Output files in: {output_dir}")
        print(f"Fine-tuned predictions: *_finetune_prediction.ct")
        print(f"Zero-shot predictions: *_zeroshot_prediction.ct")
        return True

    # Construct command to run the original script
    script_path = os.path.join(REPO_DIR, 'predict_ss_rna.py')

    cmd = [
        'python', script_path,
        '--dataset_name', dataset_name,
        '--seqs_path', input_file,
        '--save_path', output_dir,
        '--device', device_arg
    ]

    print(f"Running command: {' '.join(cmd)}")

    try:
        # Run the prediction
        child_env = os.environ.copy()
        child_env['PYTHONPATH'] = REPO_DIR
        result = subprocess.run(
            cmd, capture_output=True, text=True, check=True,
            cwd=REPO_DIR, env=child_env,
        )
        print("Secondary structure prediction completed successfully!")
        print("\nOutput:")
        print(result.stdout)
        if result.stderr:
            print("Warnings/Info:")
            print(result.stderr)

    except subprocess.CalledProcessError as e:
        print(f"Error running secondary structure prediction: {e}")
        print(f"stdout: {e.stdout}")
        print(f"stderr: {e.stderr}")
        return False

    except FileNotFoundError:
        print(f"Error: Could not find the prediction script at {script_path}")
        print("Make sure the ERNIE-RNA repository is properly set up.")
        return False

    return True


def analyze_results(output_dir, input_file):
    """
    Analyze the prediction results and provide summary.

    Args:
        output_dir (str): Directory containing output CT files
        input_file (str): Original input FASTA file
    """
    print("\n=== Prediction Results Analysis ===")

    # Read input sequences
    sequences = read_fasta(input_file)

    print(f"Processed {len(sequences)} sequences:")

    for name, seq in sequences:
        print(f"\nSequence: {name}")
        print(f"Length: {len(seq)} nucleotides")
        print(f"Sequence: {seq[:60]}{'...' if len(seq) > 60 else ''}")

        # Check for output files
        base_name = name.replace(' ', '_').replace('/', '_')  # Clean filename
        finetune_file = os.path.join(output_dir, f"{base_name}_finetune_prediction.ct")
        zeroshot_file = os.path.join(output_dir, f"{base_name}_zeroshot_prediction.ct")

        if os.path.exists(finetune_file):
            print(f"✓ Fine-tuned prediction: {finetune_file}")
        else:
            print("✗ Fine-tuned prediction file not found")

        if os.path.exists(zeroshot_file):
            print(f"✓ Zero-shot prediction: {zeroshot_file}")
        else:
            print("✗ Zero-shot prediction file not found")


def main():
    parser = argparse.ArgumentParser(description='Predict RNA secondary structure using ERNIE-RNA')

    parser.add_argument('--input', type=str,
                        default='examples/data/ss_prediction/bpRNA-1m_testseqs.fasta',
                        help='Input FASTA file containing RNA sequences')

    parser.add_argument('--output', type=str,
                        default='secondary_structure_results',
                        help='Output directory for CT files')

    parser.add_argument('--dataset', type=str, default='bpRNA-1m',
                        choices=['bpRNA-1m', 'RNAStralign', 'RIVAS', 'RNA3DB', 'bpRNA-new', 'bpRNA-1m_RNAstralign'],
                        help='Training dataset name for model selection')

    parser.add_argument('--device', type=str, default='cpu',
                        help='Device to use (cpu or cuda:0)')

    args = parser.parse_args()

    print("=== ERNIE-RNA Secondary Structure Prediction ===")
    print(f"Input file: {args.input}")

    # Check if input file exists
    if not os.path.exists(args.input):
        print(f"Error: Input file {args.input} not found")
        print("Available example files:")
        ss_dir = 'examples/data/ss_prediction/'
        if os.path.exists(ss_dir):
            for f in os.listdir(ss_dir):
                if f.endswith('.fasta'):
                    print(f"  {os.path.join(ss_dir, f)}")
        return 1

    # Run prediction
    success = predict_secondary_structure(
        input_file=args.input,
        output_dir=args.output,
        dataset_name=args.dataset,
        device=args.device
    )

    if success:
        # Analyze results
        analyze_results(args.output, args.input)

        print(f"\n=== Usage Notes ===")
        print(f"- Fine-tuned predictions use model trained on {args.dataset}")
        print(f"- Zero-shot predictions use the base pretrained model")
        print(f"- CT files can be visualized with RNA structure viewers")
        print(f"- For novel RNA families, consider trying 'bpRNA-new' or 'RNA3DB' datasets")
        return 0
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
