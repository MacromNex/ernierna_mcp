#!/usr/bin/env python3
"""
Script: secondary_structure_prediction.py
Description: Predict RNA secondary structure using ERNIE-RNA model

Original Use Case: examples/use_case_2_secondary_structure.py
Dependencies Removed: Inlined FASTA parsing, simplified subprocess calls

Usage:
    python scripts/secondary_structure_prediction.py --input <input_file> --output <output_dir>

Example:
    python scripts/secondary_structure_prediction.py --input examples/data/test.fasta --output results/structures
"""

# ==============================================================================
# Minimal Imports (only essential packages)
# ==============================================================================
import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Union, Optional, Dict, Any, List, Tuple
try:
    from lib.config import load_config
    from lib.parsers import read_fasta as strict_read_fasta
    from lib.runtime import model_python, upstream_env
except ImportError:
    from scripts.lib.config import load_config
    from scripts.lib.parsers import read_fasta as strict_read_fasta
    from scripts.lib.runtime import model_python, upstream_env

# ==============================================================================
# Configuration (extracted from use case)
# ==============================================================================
DEFAULT_CONFIG = {
    "dataset_name": "bpRNA-1m",
    "available_datasets": [
        "bpRNA-1m",
        "RNAStralign",
        "RIVAS",
        "RNA3DB",
        "bpRNA-new",
        "bpRNA-1m_RNAstralign"
    ],
    "device": "cpu",
    "use_mock_mode": True,  # Default to mock when models not available
    "repo_script": "predict_ss_rna.py"
}

# ==============================================================================
# Inlined Utility Functions (simplified from repo)
# ==============================================================================
def read_fasta(file_path: Path) -> List[Tuple[str, str]]:
    """
    Read FASTA file and return sequences with their names.
    Inlined from use case.

    Args:
        file_path: Path to FASTA file

    Returns:
        list: List of tuples (name, sequence)
    """
    return strict_read_fasta(file_path)

def save_ct_file(sequence: str, seq_name: str, output_path: Path, prediction_type: str = "mock") -> None:
    """
    Save RNA secondary structure in CT format.
    Simplified CT format writer.

    Args:
        sequence: RNA sequence
        seq_name: Name of the sequence
        output_path: Path to save CT file
        prediction_type: Type of prediction (for header)
    """
    seq_len = len(sequence)

    with open(output_path, 'w') as f:
        # CT header
        f.write(f"    {seq_len}  {seq_name} {prediction_type} prediction\n")

        # CT body - format: index nucleotide previous next pair position
        for i, nucleotide in enumerate(sequence, 1):
            prev_idx = i - 1 if i > 1 else 0
            next_idx = i + 1 if i < seq_len else 0
            pair_idx = 0  # No pairing in mock mode
            f.write(f"{i:6}  {nucleotide}  {prev_idx:6}  {next_idx:6}  {pair_idx:6}  {i:6}\n")

def create_mock_predictions(sequences: List[Tuple[str, str]], output_dir: Path) -> Dict[str, List[str]]:
    """Create mock secondary structure predictions."""
    output_files = {"fine_tuned": [], "zero_shot": []}

    for seq_name, sequence in sequences:
        # Clean sequence name for filename
        clean_name = seq_name.replace(' ', '_').replace('/', '_')

        # Create fine-tuned prediction
        ft_path = output_dir / f"{clean_name}_finetune_prediction.ct"
        save_ct_file(sequence, seq_name, ft_path, "Fine-tuned")
        output_files["fine_tuned"].append(str(ft_path))

        # Create zero-shot prediction
        zs_path = output_dir / f"{clean_name}_zeroshot_prediction.ct"
        save_ct_file(sequence, seq_name, zs_path, "Zero-shot")
        output_files["zero_shot"].append(str(zs_path))

        print(f"Created mock CT files for {seq_name}")

    return output_files

def get_repo_script_path() -> Path:
    """Get path to the repo secondary structure prediction script."""
    repo_path = Path(__file__).parent.parent / "repo" / "ERNIE-RNA" / "predict_ss_rna.py"

    if not repo_path.exists():
        raise FileNotFoundError(f"Repo script not found: {repo_path}")

    return repo_path

def run_real_prediction(input_file: Path, output_dir: Path, dataset_name: str, device: str) -> bool:
    """Run the real ERNIE-RNA secondary structure prediction."""
    script_path = get_repo_script_path()

    # Map the wrapper device string to the upstream --device contract.
    device_arg = "0" if device.startswith("cuda") else "-1"

    cmd = [
        model_python(), str(script_path),
        '--dataset_name', dataset_name,
        '--seqs_path', str(Path(input_file).expanduser().resolve()),
        '--save_path', str(output_dir),
        '--device', device_arg
    ]

    print(f"Running command: {' '.join(cmd)}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            cwd=str(script_path.parent),
            env=upstream_env(script_path),
        )
        print("Secondary structure prediction completed successfully!")
        print("\nOutput:")
        print(result.stdout)
        return True

    except subprocess.CalledProcessError as e:
        print(f"Error running prediction script: {e}")
        print(f"stdout: {e.stdout}")
        print(f"stderr: {e.stderr}")
        return False

# ==============================================================================
# Core Function (main logic extracted from use case)
# ==============================================================================
def run_secondary_structure_prediction(
    input_file: Union[str, Path],
    output_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Main function for RNA secondary structure prediction.

    Args:
        input_file: Path to input FASTA file containing RNA sequences
        output_dir: Directory to save structure predictions (optional)
        config: Configuration dict (uses DEFAULT_CONFIG if not provided)
        **kwargs: Override specific config parameters

    Returns:
        Dict containing:
            - result: Prediction results and file paths
            - output_dir: Directory containing output files
            - metadata: Execution metadata

    Example:
        >>> result = run_secondary_structure_prediction("sequences.fasta", "structures/")
        >>> print(result['output_dir'])
    """
    # Setup
    input_file = Path(input_file).expanduser().resolve()
    if "config_file" in kwargs:
        file_config = load_config(kwargs.pop("config_file"))
        config = {**file_config, **(config or {})}
    if "mock_mode" in kwargs:
        kwargs["use_mock_mode"] = bool(kwargs.pop("mock_mode"))
    explicit = kwargs.pop("use_mock_mode", None)
    config = {**DEFAULT_CONFIG, **(config or {})}
    if explicit is not None:
        config["use_mock_mode"] = explicit
    config.update(kwargs)

    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    # Setup output directory
    if output_dir is None:
        output_dir = Path(f"results/secondary_structures_{input_file.stem}")
    else:
        output_dir = Path(output_dir)
    output_dir = output_dir.expanduser().resolve()

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Processing RNA sequences from: {input_file}")
    print(f"Output directory: {output_dir}")
    print(f"Dataset: {config['dataset_name']}")
    print(f"Device: {config['device']}")

    # Validate dataset
    if config['dataset_name'] not in config['available_datasets']:
        print(f"Warning: Unknown dataset {config['dataset_name']}")
        print(f"Available datasets: {', '.join(config['available_datasets'])}")

    # Read input sequences
    sequences = read_fasta(input_file)
    print(f"Loaded {len(sequences)} sequences")

    if not sequences:
        raise ValueError("No sequences found in input file")

    use_mock_mode = config.get("use_mock_mode", False)
    success = False
    result_files = {}

    if not use_mock_mode:
        try:
            print("Attempting real ERNIE-RNA prediction...")
            success = run_real_prediction(
                input_file, output_dir,
                config['dataset_name'], config['device']
            )

            if success:
                # Scan output directory for generated files
                ft_files = list(output_dir.glob("*_finetune_prediction.ct"))
                zs_files = list(output_dir.glob("*_zeroshot_prediction.ct"))

                result_files = {
                    "fine_tuned": [str(f) for f in ft_files],
                    "zero_shot": [str(f) for f in zs_files]
                }
                if not ft_files and not zs_files:
                    raise RuntimeError("Real secondary-structure prediction produced no CT files")
            else:
                raise RuntimeError("Real secondary-structure prediction returned failure")

        except Exception as e:
            raise RuntimeError(f"Real secondary-structure prediction failed: {e}") from e

    if use_mock_mode:
        print("Using mock mode as requested...")
        result_files = create_mock_predictions(sequences, output_dir)
        print(f"Mock prediction completed! Files in: {output_dir}")

    # Prepare result
    result = {
        "prediction_files": result_files,
        "sequences": [(name, seq) for name, seq in sequences],
        "method": "real" if success and not config.get("use_mock_mode", False) else "mock"
    }

    return {
        "result": result,
        "output_dir": str(output_dir),
        "metadata": {
            "input_file": str(input_file),
            "config": config,
            "num_sequences": len(sequences),
            "dataset": config['dataset_name'],
            "prediction_method": result["method"]
        }
    }

# ==============================================================================
# CLI Interface
# ==============================================================================
def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('--input', '-i', required=True,
                       help='Input FASTA file path containing RNA sequences')
    parser.add_argument('--output', '-o',
                       help='Output directory for structure predictions')
    parser.add_argument('--config', '-c',
                       help='Config file (JSON format)')
    parser.add_argument('--dataset',
                       help='Dataset name for prediction model')
    parser.add_argument('--device',
                       help='Computing device (cpu or cuda:0)')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--mock-mode', action='store_true',
                      help='Force mock mode (useful for testing)')
    mode.add_argument('--real-mode', action='store_true',
                      help='Require real model inference')

    args = parser.parse_args()

    # Load config if provided
    config = None
    if args.config:
        config = load_config(args.config)

    # Override with command line arguments
    overrides = {}
    if args.dataset:
        overrides['dataset_name'] = args.dataset
    if args.device:
        overrides['device'] = args.device
    if args.mock_mode:
        overrides['use_mock_mode'] = True
    if args.real_mode:
        overrides['use_mock_mode'] = False

    try:
        # Run secondary structure prediction
        result = run_secondary_structure_prediction(
            input_file=args.input,
            output_dir=args.output,
            config=config,
            **overrides
        )

        print(f"\n✅ Success: Files saved to {result.get('output_dir')}")

        # Print summary
        metadata = result['metadata']
        pred_files = result['result']['prediction_files']

        print(f"\nProcessed {metadata['num_sequences']} sequences")
        print(f"Dataset: {metadata['dataset']}")
        print(f"Method: {metadata['prediction_method']}")
        print(f"Fine-tuned predictions: {len(pred_files.get('fine_tuned', []))}")
        print(f"Zero-shot predictions: {len(pred_files.get('zero_shot', []))}")

        return result

    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
