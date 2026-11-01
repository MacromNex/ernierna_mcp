#!/usr/bin/env python3
"""
Script: mrl_prediction.py
Description: Predict Mean Ribosome Loading (MRL) for 5' UTR sequences using ERNIE-RNA

Original Use Case: examples/use_case_4_mrl_prediction.py
Dependencies Removed: Inlined FASTA parsing, simplified subprocess calls

Usage:
    python scripts/mrl_prediction.py --input <input_file> --output <output_dir>

Example:
    python scripts/mrl_prediction.py --input examples/data/MRL_data/seqs.fasta --output results/mrl_predictions
"""

# ==============================================================================
# Minimal Imports (only essential packages)
# ==============================================================================
import argparse
import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Union, Optional, Dict, Any, List, Tuple
try:
    from lib.config import load_config
    from lib.parsers import read_fasta as strict_read_fasta, _validate_record
    from lib.runtime import model_python, upstream_env
except ImportError:
    from scripts.lib.config import load_config
    from scripts.lib.parsers import read_fasta as strict_read_fasta, _validate_record
    from scripts.lib.runtime import model_python, upstream_env

# Essential scientific packages
import numpy as np

# ==============================================================================
# Configuration (extracted from use case)
# ==============================================================================
DEFAULT_CONFIG = {
    "device": "cpu",
    "use_mock_mode": True,  # Default to mock when models not available
    "repo_script": "predict_MRL.py",
    "bert_checkpoint": "./checkpoint/ERNIE-RNA_checkpoint/ERNIE-RNA_pretrain.pt",
    "mrl_model_checkpoint": "./checkpoint/ERNIE-RNA_UTR_MRL_checkpoint/ERNIE-RNA-UTR_ML_CNN_checkpoint.pt",
    "scaler_path": "./checkpoint/ERNIE-RNA_UTR_MRL_checkpoint/scaler.save",
    "output_format": "csv"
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
    sequences = []
    with open(file_path, 'r') as f:
        current_name = None
        current_seq = ""

        for line in f:
            line = line.strip()
            if line.startswith('>'):
                if current_name is not None:
                    sequences.append((current_name, current_seq))
                current_name = line[1:]  # Remove '>' character
                current_seq = ""
            elif line:
                current_seq += line.upper()

        # Don't forget the last sequence
        if current_name is not None:
            sequences.append((current_name, current_seq))

    return sequences

def load_sequences_from_file(file_path: Path) -> List[Tuple[str, str]]:
    """Load sequences from file, supporting both FASTA and plain text formats."""
    try:
        # Try FASTA format first
        if file_path.suffix.lower() in ['.fasta', '.fa', '.fas']:
            return read_fasta(file_path)

        # Check if content looks like FASTA
        with open(file_path, 'r') as f:
            first_line = f.readline().strip()
            if first_line.startswith('>'):
                return read_fasta(file_path)

        # Plain text format - one sequence per line
        sequences = []
        with open(file_path, 'r') as f:
            for i, line in enumerate(f, 1):
                line = line.strip()
                if line and not line.startswith('#'):
                    sequence = line.upper()
                    _validate_record(f"seq_{i}", sequence)
                    sequences.append((f"seq_{i}", sequence))

        return sequences

    except Exception as e:
        raise ValueError(f"Error reading sequences from {file_path}: {e}")

def save_mrl_predictions_csv(predictions: List[Dict[str, Any]], output_path: Path) -> None:
    """Save MRL predictions in CSV format."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', newline='') as csvfile:
        fieldnames = ['sequence_name', 'sequence_length', 'sequence', 'mrl_score', 'confidence']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        writer.writeheader()
        for pred in predictions:
            writer.writerow(pred)

def save_mrl_predictions_text(predictions: List[Dict[str, Any]], sequences: List[Tuple[str, str]], output_path: Path) -> None:
    """Save detailed MRL predictions in text format."""
    with open(output_path, 'w') as f:
        f.write("MRL Prediction Results\n")
        f.write("=" * 50 + "\n\n")

        f.write(f"Total sequences: {len(predictions)}\n")
        f.write(f"Average MRL score: {np.mean([p['mrl_score'] for p in predictions]):.6f}\n")
        f.write(f"Score range: {min(p['mrl_score'] for p in predictions):.6f} - {max(p['mrl_score'] for p in predictions):.6f}\n\n")

        for i, (pred, (seq_name, sequence)) in enumerate(zip(predictions, sequences), 1):
            f.write(f"Sequence {i}: {seq_name}\n")
            f.write(f"Length: {pred['sequence_length']} nucleotides\n")
            f.write(f"MRL Score: {pred['mrl_score']:.6f}\n")
            confidence = pred.get("confidence")
            if confidence is not None:
                f.write(f"Confidence: {confidence:.3f}\n")
            f.write(f"Sequence: {sequence[:100]}{'...' if len(sequence) > 100 else ''}\n")
            f.write("-" * 50 + "\n\n")

def create_mock_mrl_predictions(sequences: List[Tuple[str, str]]) -> List[Dict[str, Any]]:
    """Create realistic mock MRL predictions."""
    predictions = []

    # Set random seed for reproducible results
    np.random.seed(42)

    for seq_name, sequence in sequences:
        # Generate realistic MRL score based on sequence characteristics
        seq_len = len(sequence)

        # Base score influenced by length (longer sequences tend to have different patterns)
        base_score = 0.5 + (seq_len % 100) / 200.0  # Varies between 0.5-1.0

        # Add some variation based on nucleotide composition
        gc_content = (sequence.count('G') + sequence.count('C')) / max(len(sequence), 1)
        composition_factor = 0.2 * (gc_content - 0.5)  # -0.1 to +0.1

        # Add random variation
        random_factor = np.random.normal(0, 0.1)

        # Final MRL score (typically between 0 and 1)
        mrl_score = max(0.0, min(1.0, base_score + composition_factor + random_factor))

        # Mock confidence score
        confidence = np.random.uniform(0.7, 0.95)

        predictions.append({
            'sequence_name': seq_name,
            'sequence_length': seq_len,
            'sequence': sequence,
            'mrl_score': mrl_score,
            'confidence': confidence
        })

    return predictions

def get_repo_script_path() -> Path:
    """Get path to the repo MRL prediction script."""
    repo_path = Path(__file__).parent.parent / "repo" / "ERNIE-RNA" / "predict_MRL.py"

    if not repo_path.exists():
        raise FileNotFoundError(f"Repo script not found: {repo_path}")

    return repo_path


def _remap_checkpoint(model_path: Path, output_dir: Path, script_path: Path) -> Path:
    """Copy a checkpoint with all storages mapped to CPU for portability."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        suffix=".pt",
        prefix=".ernierna_mrl_",
        dir=output_dir,
        delete=False,
    ) as temporary:
        remapped = Path(temporary.name)
    code = (
        "import sys, torch; "
        "obj=torch.load(sys.argv[1], map_location='cpu'); "
        "torch.save(obj, sys.argv[2])"
    )
    subprocess.run(
        [model_python(), "-c", code, str(model_path), str(remapped)],
        capture_output=True,
        text=True,
        check=True,
        cwd=str(script_path.parent),
        env=upstream_env(script_path),
    )
    return remapped


def run_real_prediction(input_file: Path, output_dir: Path, config: Dict[str, Any]) -> bool:
    """Run the real ERNIE-RNA MRL prediction."""
    script_path = get_repo_script_path()
    remapped_checkpoint = None

    # Map device to the upstream integer-only option.
    device_arg = "0" if str(config["device"]).startswith("cuda") else "-1"
    model_path = Path(config['mrl_model_checkpoint']).expanduser().resolve()
    if config.get("remap_checkpoint", True):
        remapped_checkpoint = _remap_checkpoint(model_path, output_dir, script_path)
        model_path = remapped_checkpoint

    cmd = [
        model_python(), str(script_path),
        '--data_roots', str(Path(input_file).expanduser().resolve()),
        '--output_dir', str(output_dir),
        '--bert_path', str(Path(config['bert_checkpoint']).expanduser().resolve()),
        '--model_root', str(model_path),
        '--scaler_root', str(Path(config['scaler_path']).expanduser().resolve()),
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
        print("MRL prediction completed successfully!")

        if result.stdout:
            print("Output:")
            print(result.stdout)

        return True

    except subprocess.CalledProcessError as e:
        print(f"Error running prediction script: {e}")
        print(f"stdout: {e.stdout}")
        print(f"stderr: {e.stderr}")
        return False
    finally:
        if remapped_checkpoint is not None:
            try:
                remapped_checkpoint.unlink()
            except OSError:
                pass


def parse_real_predictions(output_dir: Path, sequences: List[Tuple[str, str]]) -> List[Dict[str, Any]]:
    """Parse the upstream prediction.txt as ``<sequence>\\t<value>`` rows."""
    prediction_file = output_dir / "prediction.txt"
    if not prediction_file.is_file():
        raise RuntimeError(f"Real MRL prediction did not create {prediction_file}")
    rows = []
    by_sequence = {}
    for line in prediction_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 2:
            raise ValueError(f"Malformed MRL prediction row: {line!r}")
        sequence, value = parts
        try:
            score = float(value)
        except ValueError as exc:
            raise ValueError(f"Non-numeric MRL prediction: {value!r}") from exc
        if not np.isfinite(score):
            raise ValueError(f"Non-finite MRL prediction: {score}")
        by_sequence[sequence] = score
    missing = [name for name, sequence in sequences if sequence not in by_sequence]
    if missing:
        raise ValueError(f"Real MRL output is missing sequences: {', '.join(missing)}")
    for name, sequence in sequences:
        rows.append({
            "sequence_name": name,
            "sequence_length": len(sequence),
            "sequence": sequence,
            "mrl_score": by_sequence[sequence],
            "confidence": None,
        })
    return rows

# ==============================================================================
# Core Function (main logic extracted from use case)
# ==============================================================================
def run_mrl_prediction(
    input_file: Union[str, Path],
    output_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Main function for MRL (Mean Ribosome Loading) prediction.

    Args:
        input_file: Path to input file containing 5' UTR sequences
        output_dir: Directory to save MRL predictions (optional)
        config: Configuration dict (uses DEFAULT_CONFIG if not provided)
        **kwargs: Override specific config parameters

    Returns:
        Dict containing:
            - result: Prediction results and file paths
            - output_dir: Directory containing output files
            - metadata: Execution metadata

    Example:
        >>> result = run_mrl_prediction("utr_sequences.fasta", "mrl_results/")
        >>> print(result['output_dir'])
    """
    # Setup
    input_file = Path(input_file).expanduser().resolve()
    requested_output = kwargs.pop("output_file", None)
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

    if output_dir is None:
        output_dir = Path(f"results/mrl_prediction_{input_file.stem}")
    else:
        output_dir = Path(output_dir)
    output_dir = output_dir.expanduser().resolve()
    if requested_output:
        requested_output = Path(requested_output).expanduser().resolve()
        output_dir = requested_output.parent
        output_dir.mkdir(parents=True, exist_ok=True)

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Processing 5' UTR sequences from: {input_file}")
    print(f"Output directory: {output_dir}")
    print(f"Device: {config['device']}")

    # Load sequences
    sequences = load_sequences_from_file(input_file)
    print(f"Loaded {len(sequences)} sequences")

    if not sequences:
        raise ValueError("No sequences found in input file")

    # Display sequence info
    total_length = sum(len(seq) for _, seq in sequences)
    avg_length = total_length / len(sequences)
    print(f"Average sequence length: {avg_length:.1f} nucleotides")

    for i, (name, seq) in enumerate(sequences[:3], 1):  # Show first 3
        print(f"  Sequence {i} ({name}): {len(seq)} nucleotides")

    if len(sequences) > 3:
        print(f"  ... and {len(sequences) - 3} more sequences")

    # Check if models are available
    bert_model_exists = Path(config['bert_checkpoint']).exists()
    mrl_model_exists = Path(config['mrl_model_checkpoint']).exists()
    scaler_exists = Path(config['scaler_path']).exists()

    use_mock_mode = config.get("use_mock_mode", False)
    success = False
    predictions = []

    if not use_mock_mode and not all([bert_model_exists, mrl_model_exists, scaler_exists]):
        missing = [
            name for name, exists in (
                ("BERT model", bert_model_exists),
                ("MRL model", mrl_model_exists),
                ("Scaler", scaler_exists),
            )
            if not exists
        ]
        raise FileNotFoundError(
            f"Real MRL prediction requires missing assets: {', '.join(missing)}"
        )

    if not use_mock_mode:
        try:
            print("Attempting real ERNIE-RNA MRL prediction...")
            success = run_real_prediction(input_file, output_dir, config)

            if success:
                predictions = parse_real_predictions(output_dir, sequences)
                csv_file = Path(requested_output) if requested_output else output_dir / "mrl_predictions.csv"
                text_file = output_dir / "mrl_detailed_results.txt"
                save_mrl_predictions_csv(predictions, csv_file)
                save_mrl_predictions_text(predictions, sequences, text_file)
            else:
                raise RuntimeError("Real MRL prediction returned failure")

        except Exception as e:
            raise RuntimeError(f"Real MRL prediction failed: {e}") from e

    if use_mock_mode:
        print("Using mock mode as requested...")
        predictions = create_mock_mrl_predictions(sequences)

        # Save mock results
        csv_file = Path(requested_output) if requested_output else output_dir / "mrl_predictions.csv"
        text_file = output_dir / "mrl_detailed_results.txt"

        save_mrl_predictions_csv(predictions, csv_file)
        save_mrl_predictions_text(predictions, sequences, text_file)

        print(f"Mock MRL predictions saved!")
        print(f"  CSV format: {csv_file}")
        print(f"  Detailed text: {text_file}")

    # Analyze results
    if predictions:
        mrl_scores = [p['mrl_score'] for p in predictions]
        analysis = {
            "num_sequences": len(predictions),
            "mean_mrl": float(np.mean(mrl_scores)),
            "std_mrl": float(np.std(mrl_scores)),
            "min_mrl": float(np.min(mrl_scores)),
            "max_mrl": float(np.max(mrl_scores)),
            "median_mrl": float(np.median(mrl_scores))
        }
    else:
        analysis = {}

    # Prepare result
    result = {
        "predictions": predictions,
        "sequences": sequences,
        "analysis": analysis,
        "method": "real" if success and not config.get("use_mock_mode", False) else "mock",
        "output_files": {
            "csv": str(Path(requested_output)) if requested_output else str(output_dir / "mrl_predictions.csv"),
            "text": str(output_dir / "mrl_detailed_results.txt"),
        }
    }

    return {
        "result": result,
        "output_dir": str(output_dir),
        "metadata": {
            "input_file": str(input_file),
            "config": config,
            "num_sequences": len(sequences),
            "prediction_method": result["method"],
            "average_sequence_length": avg_length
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
                       help='Input file path containing 5\' UTR sequences')
    parser.add_argument('--output', '-o',
                       help='Output directory for MRL predictions')
    parser.add_argument('--config', '-c',
                       help='Config file (JSON format)')
    parser.add_argument('--device',
                       help='Computing device (cpu or cuda:0)')
    parser.add_argument('--bert-path',
                       help='Path to ERNIE-RNA BERT model checkpoint')
    parser.add_argument('--model-path',
                       help='Path to MRL prediction model checkpoint')
    parser.add_argument('--scaler-path',
                       help='Path to normalization scaler file')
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
    if args.device:
        overrides['device'] = args.device
    if args.bert_path:
        overrides['bert_checkpoint'] = args.bert_path
    if args.model_path:
        overrides['mrl_model_checkpoint'] = args.model_path
    if args.scaler_path:
        overrides['scaler_path'] = args.scaler_path
    if args.mock_mode:
        overrides['use_mock_mode'] = True
    if args.real_mode:
        overrides['use_mock_mode'] = False

    try:
        # Run MRL prediction
        result = run_mrl_prediction(
            input_file=args.input,
            output_dir=args.output,
            config=config,
            **overrides
        )

        print(f"\n✅ Success: Files saved to {result.get('output_dir')}")

        # Print summary
        metadata = result['metadata']
        analysis = result['result']['analysis']

        print(f"\nProcessed {metadata['num_sequences']} sequences")
        print(f"Method: {metadata['prediction_method']}")
        print(f"Average sequence length: {metadata['average_sequence_length']:.1f} nt")

        if analysis:
            print(f"\nMRL Score Statistics:")
            print(f"  Mean: {analysis['mean_mrl']:.6f}")
            print(f"  Std:  {analysis['std_mrl']:.6f}")
            print(f"  Min:  {analysis['min_mrl']:.6f}")
            print(f"  Max:  {analysis['max_mrl']:.6f}")

        # Show top predictions
        predictions = result['result']['predictions']
        if predictions:
            print(f"\nTop 3 Predictions:")
            sorted_preds = sorted(predictions, key=lambda x: x['mrl_score'], reverse=True)
            for i, pred in enumerate(sorted_preds[:3], 1):
                print(f"  {i}. {pred['sequence_name']}: MRL={pred['mrl_score']:.6f}")

        return result

    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
