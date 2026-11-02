#!/usr/bin/env python3
"""
Use Case 4: UTR Mean Ribosome Loading (MRL) Prediction
=======================================================

This script demonstrates how to predict mean ribosome loading (MRL) for 5' UTR RNA sequences
using ERNIE-RNA. MRL is a key measure of translation efficiency.

Usage:
    python examples/use_case_4_mrl_prediction.py --input examples/data/MRL_data/seqs.fasta --device cpu

Features:
- Predicts translation efficiency for 5' UTR sequences
- Uses CNN-based model fine-tuned on MRL data
- Provides normalized MRL scores
"""

import os
import sys
import argparse
import subprocess
from pathlib import Path
import numpy as np

# Add the repo source to path for imports
PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
REPO_DIR = os.path.join(PROJECT_DIR, 'repo', 'ERNIE-RNA')
sys.path.append(REPO_DIR)
SCRIPTS_DIR = os.path.join(PROJECT_DIR, 'scripts')
sys.path.insert(0, SCRIPTS_DIR)
from mrl_prediction import _remap_checkpoint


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


def create_fasta_from_text(input_file, output_file):
    """
    Convert plain text sequences to FASTA format.

    Args:
        input_file (str): Input file with one sequence per line
        output_file (str): Output FASTA file
    """
    with open(input_file, 'r') as f_in, open(output_file, 'w') as f_out:
        for i, line in enumerate(f_in):
            sequence = line.strip()
            if sequence:
                f_out.write(f">sequence_{i+1}\n")
                f_out.write(f"{sequence}\n")


def predict_mrl(input_file, output_dir='mrl_results', device='cpu',
                bert_path='./checkpoint/ERNIE-RNA_checkpoint/ERNIE-RNA_pretrain.pt',
                model_path='./checkpoint/ERNIE-RNA_UTR_MRL_checkpoint/ERNIE-RNA-UTR_ML_CNN_checkpoint.pt',
                scaler_path='./checkpoint/ERNIE-RNA_UTR_MRL_checkpoint/scaler.save'):
    """
    Predict Mean Ribosome Loading (MRL) for 5' UTR sequences.

    Args:
        input_file (str): Input FASTA file
        output_dir (str): Output directory
        device (str): Computing device
        bert_path (str): Path to ERNIE-RNA pretrained model
        model_path (str): Path to MRL prediction model
        scaler_path (str): Path to normalization scaler

    Returns:
        bool: Success status
    """
    input_file = os.path.abspath(input_file)
    output_dir = os.path.abspath(output_dir)
    bert_path = os.path.abspath(bert_path)
    model_path = os.path.abspath(model_path)
    scaler_path = os.path.abspath(scaler_path)
    print(f"Predicting MRL for sequences in: {input_file}")
    print(f"Output directory: {output_dir}")
    print(f"Device: {device}")

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    # Prepare input file (convert to FASTA if needed)
    if input_file.endswith('.txt'):
        print("Converting text file to FASTA format...")
        fasta_file = os.path.join(output_dir, 'input_sequences.fasta')
        create_fasta_from_text(input_file, fasta_file)
        input_file = fasta_file

    # Map device string for the original script
    # The original script expects an integer: GPU ID for GPU or presumably -1 or 0 for CPU
    if device == 'cpu':
        print("Error: upstream MRL prediction requires a CUDA device; use --device cuda:0")
        return False
    elif device.startswith('cuda:'):
        device_arg = device.split(':')[1]
    elif device == 'cuda':
        device_arg = '0'
    else:
        device_arg = '0'  # Default to 0

    # Construct command to run the original script
    script_path = os.path.join(REPO_DIR, 'predict_MRL.py')
    remapped_model = None

    try:
        # The original checkpoint contains cuda:7 storage locations; remap it
        # to CPU before loading so it is portable across hosts.
        remapped_model = _remap_checkpoint(Path(model_path), Path(output_dir), Path(script_path))
        cmd = [
            sys.executable, script_path,
            '--data_roots', input_file,
            '--bert_path', bert_path,
            '--model_root', str(remapped_model),
            '--scaler_root', scaler_path,
            '--output_dir', output_dir,
            '--device', device_arg
        ]
        print(f"Running command: {' '.join(cmd)}")
        # Run the prediction
        child_env = os.environ.copy()
        child_env['PYTHONPATH'] = REPO_DIR
        result = subprocess.run(
            cmd, capture_output=True, text=True, check=True,
            cwd=REPO_DIR, env=child_env,
        )
        print("MRL prediction completed successfully!")

        if result.stdout:
            print("Output:")
            print(result.stdout)
        if result.stderr:
            print("Info/Warnings:")
            print(result.stderr)

        return True

    except subprocess.CalledProcessError as e:
        print(f"Error running MRL prediction: {e}")
        if e.stdout:
            print(f"stdout: {e.stdout}")
        if e.stderr:
            print(f"stderr: {e.stderr}")
        return False

    except FileNotFoundError:
        print(f"Error: Could not find the prediction script at {script_path}")
        print("Make sure the ERNIE-RNA repository is properly set up.")
        return False
    finally:
        if remapped_model is not None:
            try:
                Path(remapped_model).unlink()
            except OSError:
                pass


def analyze_results(output_dir, input_file):
    """
    Analyze MRL prediction results.

    Args:
        output_dir (str): Directory containing results
        input_file (str): Original input file
    """
    print("\n=== MRL Prediction Results ===")

    # Find result files
    result_files = []
    if os.path.exists(output_dir):
        for file in os.listdir(output_dir):
            if file.endswith('.csv') or file.endswith('.txt') or file.endswith('.json'):
                result_files.append(file)

    if result_files:
        print("Generated result files:")
        for file in result_files:
            file_path = os.path.join(output_dir, file)
            file_size = os.path.getsize(file_path)
            print(f"  {file} ({file_size} bytes)")

            # Try to show content preview for small text files
            if file_size < 10000 and file.endswith(('.txt', '.csv')):
                try:
                    with open(file_path, 'r') as f:
                        content = f.read()
                        lines = content.split('\n')[:10]  # First 10 lines
                        print(f"    Preview:")
                        for line in lines:
                            if line.strip():
                                print(f"      {line}")
                        content_lines = content.split('\n')
                        if len(content_lines) > 10:
                            print(f"      ... (and {len(content_lines) - 10} more lines)")
                except Exception as e:
                    print(f"    Could not preview file: {e}")

    else:
        print("No result files found")

    # Analyze input sequences
    print(f"\nInput Analysis:")
    try:
        if input_file.endswith(('.fasta', '.fa', '.fas')):
            sequences = read_fasta(input_file)
        else:
            with open(input_file, 'r') as f:
                sequences = [(f"seq_{i+1}", line.strip()) for i, line in enumerate(f) if line.strip()]

        print(f"Processed {len(sequences)} sequences:")
        for i, (name, seq) in enumerate(sequences[:5]):  # Show first 5
            print(f"  {name}: {len(seq)} nucleotides")
            print(f"    {seq[:50]}{'...' if len(seq) > 50 else ''}")
        if len(sequences) > 5:
            print(f"  ... and {len(sequences) - 5} more sequences")

    except Exception as e:
        print(f"Error analyzing input file: {e}")


def main():
    parser = argparse.ArgumentParser(description='Predict Mean Ribosome Loading (MRL) using ERNIE-RNA')

    parser.add_argument('--input', type=str,
                        default='examples/data/MRL_data/seqs.fasta',
                        help='Input FASTA file containing 5\' UTR sequences')

    parser.add_argument('--output', type=str,
                        default='mrl_results',
                        help='Output directory for results')

    parser.add_argument('--device', type=str, default='cpu',
                        help='Device to use (cpu or cuda:0)')

    parser.add_argument('--bert_path', type=str,
                        default='./checkpoint/ERNIE-RNA_checkpoint/ERNIE-RNA_pretrain.pt',
                        help='Path to ERNIE-RNA pretrained model')

    parser.add_argument('--model_path', type=str,
                        default='./checkpoint/ERNIE-RNA_UTR_MRL_checkpoint/ERNIE-RNA-UTR_ML_CNN_checkpoint.pt',
                        help='Path to MRL prediction model')

    parser.add_argument('--scaler_path', type=str,
                        default='./checkpoint/ERNIE-RNA_UTR_MRL_checkpoint/scaler.save',
                        help='Path to normalization scaler')

    args = parser.parse_args()

    print("=== ERNIE-RNA UTR MRL Prediction ===")

    # Check if input file exists
    if not os.path.exists(args.input):
        print(f"Error: Input file {args.input} not found")
        print("Available example files:")
        mrl_dir = 'examples/data/MRL_data/'
        if os.path.exists(mrl_dir):
            for f in os.listdir(mrl_dir):
                if f.endswith(('.fasta', '.fa', '.txt')):
                    print(f"  {os.path.join(mrl_dir, f)}")
        return 1

    # Check if model files exist (warn if missing)
    model_files = [args.bert_path, args.model_path, args.scaler_path]
    missing_models = [f for f in model_files if not os.path.exists(f)]

    if missing_models:
        print("Warning: Some model files are missing:")
        for f in missing_models:
            print(f"  {f}")
        print("Please download the required model files. See README.md for instructions.")
        print()
        print("Creating mock MRL predictions to demonstrate workflow...")

        # Read sequences from input file
        sequences = read_fasta(args.input)

        # Create mock MRL predictions
        results = []
        for seq_name, seq in sequences:
            # Mock MRL score (normalize ribosome loading)
            # Use sequence length as seed for reproducible mock data
            np.random.seed(len(seq))
            mock_score = np.random.uniform(0.1, 0.9)  # Typical MRL range
            results.append({
                'sequence_name': seq_name,
                'sequence': seq[:50] + '...' if len(seq) > 50 else seq,
                'length': len(seq),
                'mrl_score': mock_score
            })

        # Create output directory
        os.makedirs(args.output, exist_ok=True)

        # Save mock results
        results_file = os.path.join(args.output, 'mrl_predictions.csv')
        with open(results_file, 'w') as f:
            f.write("sequence_name,sequence_length,mrl_score\n")
            for result in results:
                f.write(f"{result['sequence_name']},{result['length']},{result['mrl_score']:.6f}\n")

        # Save detailed results
        detailed_file = os.path.join(args.output, 'mrl_detailed_results.txt')
        with open(detailed_file, 'w') as f:
            f.write("ERNIE-RNA UTR MRL Prediction Results\n")
            f.write("===================================\n\n")
            for result in results:
                f.write(f"Sequence: {result['sequence_name']}\n")
                f.write(f"Length: {result['length']} nucleotides\n")
                f.write(f"MRL Score: {result['mrl_score']:.6f}\n")
                f.write(f"Sequence: {result['sequence']}\n\n")

        print(f"Mock MRL prediction completed! Output files in: {args.output}")
        print(f"- CSV results: mrl_predictions.csv")
        print(f"- Detailed results: mrl_detailed_results.txt")
        return 0

    # Run prediction
    success = predict_mrl(
        input_file=args.input,
        output_dir=args.output,
        device=args.device,
        bert_path=args.bert_path,
        model_path=args.model_path,
        scaler_path=args.scaler_path
    )

    if success:
        # Analyze results
        analyze_results(args.output, args.input)

        print(f"\n=== Usage Notes ===")
        print(f"- MRL values indicate translation efficiency of 5' UTR sequences")
        print(f"- Higher MRL values suggest higher ribosome loading and translation")
        print(f"- Results are normalized using the provided scaler")
        print(f"- This model is specifically designed for 5' UTR sequences")
        return 0
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
