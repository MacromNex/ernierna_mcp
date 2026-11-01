#!/usr/bin/env python3
"""
Script: closeness_3d_prediction.py
Description: Predict RNA 3D closeness maps using ERNIE-RNA model

Original Use Case: examples/use_case_3_3d_closeness.py
Dependencies Removed: Inlined sequence parsing and visualization, simplified subprocess calls

Usage:
    python scripts/closeness_3d_prediction.py --input <input_file> --output <output_dir>

Example:
    python scripts/closeness_3d_prediction.py --input examples/data/test_seqs.txt --output results/3d_maps --visualize
"""

# ==============================================================================
# Minimal Imports (only essential packages)
# ==============================================================================
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Union, Optional, Dict, Any, List
try:
    from lib.config import load_config
    from lib.parsers import _validate_record
    from lib.runtime import model_python, upstream_env
except ImportError:
    from scripts.lib.config import load_config
    from scripts.lib.parsers import _validate_record
    from scripts.lib.runtime import model_python, upstream_env

# Essential scientific packages
import numpy as np

# ==============================================================================
# Configuration (extracted from use case)
# ==============================================================================
DEFAULT_CONFIG = {
    "device": "cpu",
    "use_mock_mode": True,  # Default to mock when models not available
    "repo_script": "predict_3d_clossness.py",
    "visualize": False,
    "output_format": "npy"
}

# ==============================================================================
# Inlined Utility Functions (simplified from repo)
# ==============================================================================
def load_sequences(file_path: Path) -> List[str]:
    """Load RNA sequences from file. Handles both FASTA and plain text."""
    sequences = []

    with open(file_path, 'r') as f:
        content = f.read().strip()

        # Check if it's FASTA format
        if content.startswith('>'):
            current_seq = ""
            record_name = None
            for line in content.split('\n'):
                line = line.strip()
                if line.startswith('>'):
                    if current_seq:
                        _validate_record(record_name or f"sequence_{len(sequences) + 1}", current_seq.upper())
                        sequences.append(current_seq.upper())
                    record_name = line[1:].strip()
                    current_seq = ""
                elif line:
                    current_seq += line

            # Don't forget the last sequence
            if current_seq:
                _validate_record(record_name or f"sequence_{len(sequences) + 1}", current_seq.upper())
                sequences.append(current_seq.upper())

        else:
            # Plain text format - one sequence per line
            for line in content.split('\n'):
                line = line.strip()
                if line and not line.startswith('#'):
                    sequence = line.upper()
                    _validate_record(f"sequence_{len(sequences) + 1}", sequence)
                    sequences.append(sequence)

    return sequences

def create_fasta_file(sequences: List[str], fasta_path: Path) -> None:
    """Create a temporary FASTA file from sequences."""
    with open(fasta_path, 'w') as f:
        for i, seq in enumerate(sequences, 1):
            f.write(f">sequence_{i}\n")
            f.write(f"{seq}\n")


def input_record_names(input_file: Path) -> List[str]:
    """Return sanitized upstream output stems in input order."""
    text = Path(input_file).read_text(encoding="utf-8")
    if text.lstrip().startswith(">"):
        names = [
            line[1:].strip()
            for line in text.splitlines()
            if line.startswith(">")
        ]
    else:
        names = [
            f"sequence_{index}"
            for index, line in enumerate(
                line for line in text.splitlines() if line.strip() and not line.startswith("#")
            )
        ]
    sanitized = ["".join(c if c.isalnum() else "_" for c in name) for name in names]
    return [name or f"sequence_{index}" for index, name in enumerate(sanitized)]


def save_closeness_map(closeness_map: np.ndarray, output_path: Path) -> None:
    """Save closeness map to NPY file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.save(str(output_path), closeness_map)

def create_visualization(closeness_map: np.ndarray, seq_num: int, output_path: Path) -> None:
    """Create text visualization of closeness map."""
    with open(output_path, 'w') as f:
        f.write(f"3D Closeness Map for Sequence {seq_num}\n")
        f.write(f"Sequence Length: {closeness_map.shape[0]}\n")
        f.write(f"Mean Closeness: {np.mean(closeness_map):.3f}\n")
        f.write(f"Max Closeness: {np.max(closeness_map):.3f}\n")
        f.write(f"Min Closeness: {np.min(closeness_map):.3f}\n")
        f.write(f"Std Deviation: {np.std(closeness_map):.3f}\n")
        f.write("\nMatrix Statistics:\n")
        f.write(f"Diagonal mean: {np.mean(np.diag(closeness_map)):.3f}\n")
        f.write(f"Upper triangle mean: {np.mean(np.triu(closeness_map, k=1)):.3f}\n")
        f.write("\nMatrix (first 10x10 region):\n")

        display_size = min(10, closeness_map.shape[0])
        for i in range(display_size):
            row_values = [f"{closeness_map[i, j]:.2f}" for j in range(display_size)]
            f.write("  " + " ".join(row_values) + "\n")

def create_mock_closeness_map(sequence: str) -> np.ndarray:
    """Create a realistic mock 3D closeness map."""
    seq_len = len(sequence)

    # Create a symmetric matrix with distance-based patterns
    # Closer positions in sequence tend to have higher closeness scores
    closeness_map = np.zeros((seq_len, seq_len))

    # Set random seed for reproducible results
    np.random.seed(42 + seq_len)  # Different seed per sequence length

    for i in range(seq_len):
        for j in range(seq_len):
            if i == j:
                # Diagonal elements (same position)
                closeness_map[i, j] = 1.0
            else:
                # Distance-based closeness with some randomness
                distance = abs(i - j)
                base_closeness = np.exp(-distance / (seq_len * 0.1))  # Exponential decay
                noise = np.random.normal(0, 0.1)  # Add some noise
                closeness_map[i, j] = max(0, min(1, base_closeness + noise))

    # Ensure symmetry
    closeness_map = (closeness_map + closeness_map.T) / 2

    # Add some long-range interactions
    num_interactions = min(seq_len // 10, 5)  # A few long-range interactions
    for _ in range(num_interactions):
        i, j = np.random.choice(seq_len, 2, replace=False)
        interaction_strength = np.random.uniform(0.3, 0.8)
        closeness_map[i, j] = interaction_strength
        closeness_map[j, i] = interaction_strength  # Maintain symmetry

    return closeness_map

def create_mock_predictions(sequences: List[str], output_dir: Path, visualize: bool = False) -> Dict[str, List[str]]:
    """Create mock 3D closeness predictions."""
    output_files = {"closeness_maps": [], "visualizations": []}

    for i, sequence in enumerate(sequences, 1):
        print(f"Creating mock closeness map for sequence {i} (length: {len(sequence)})")

        # Create mock closeness map
        closeness_map = create_mock_closeness_map(sequence)

        # Save closeness map
        map_file = output_dir / f"sequence_{i}_3d_closeness.npy"
        save_closeness_map(closeness_map, map_file)
        output_files["closeness_maps"].append(str(map_file))

        print(f"Mock closeness map saved: {map_file.name}")

        # Create visualization if requested
        if visualize:
            viz_file = output_dir / f"sequence_{i}_3d_closeness_viz.txt"
            create_visualization(closeness_map, i, viz_file)
            output_files["visualizations"].append(str(viz_file))
            print(f"Mock visualization saved: {viz_file.name}")

    return output_files


def move_requested_map(paths: List[str], requested_output: Optional[Path]) -> List[str]:
    """Honor an explicit single-map output path without changing directory outputs."""
    if not requested_output or not paths:
        return paths
    target = Path(requested_output)
    if Path(paths[0]).resolve() == target.resolve():
        return paths
    if target.exists():
        raise FileExistsError(f"Requested output already exists: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(paths[0]), str(target))
    paths[0] = str(target)
    return paths

def get_repo_script_path() -> Path:
    """Get path to the repo 3D closeness prediction script."""
    repo_path = Path(__file__).parent.parent / "repo" / "ERNIE-RNA" / "predict_3d_clossness.py"

    if not repo_path.exists():
        raise FileNotFoundError(f"Repo script not found: {repo_path}")

    return repo_path

def run_real_prediction(input_file: Path, output_dir: Path, device: str, visualize: bool = False) -> bool:
    """Run the real ERNIE-RNA 3D closeness prediction."""
    script_path = get_repo_script_path()

    # Map device parameter
    device_arg = device if device.startswith('cpu') else device.replace(':', ':')

    output_dir.mkdir(parents=True, exist_ok=True)
    source_text = Path(input_file).read_text(encoding="utf-8")
    if source_text.lstrip().startswith(">"):
        upstream_fasta = source_text
    else:
        sequences = load_sequences(Path(input_file))
        upstream_fasta = "".join(
            f">sequence_{index}\n{sequence}\n"
            for index, sequence in enumerate(sequences)
        )
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".fasta",
        prefix=".ernierna_3d_",
        dir=output_dir,
        delete=False,
        encoding="utf-8",
    ) as temporary:
        temporary.write(upstream_fasta)
        upstream_input = Path(temporary.name)

    cmd = [
        model_python(), str(script_path),
        '--input_rna_file', str(upstream_input.resolve()),
        '--device', device_arg,
        '--output_dir', str(output_dir)
    ]

    if visualize:
        cmd.extend([
            '--visualize',
            '--plot_dir', str(Path(output_dir) / "closeness_plots"),
        ])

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
        print("3D closeness prediction completed successfully!")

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
        try:
            upstream_input.unlink()
        except OSError:
            pass

# ==============================================================================
# Core Function (main logic extracted from use case)
# ==============================================================================
def run_closeness_3d_prediction(
    input_file: Union[str, Path],
    output_dir: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Main function for RNA 3D closeness prediction.

    Args:
        input_file: Path to input file containing RNA sequences
        output_dir: Directory to save closeness predictions (optional)
        config: Configuration dict (uses DEFAULT_CONFIG if not provided)
        **kwargs: Override specific config parameters

    Returns:
        Dict containing:
            - result: Prediction results and file paths
            - output_dir: Directory containing output files
            - metadata: Execution metadata

    Example:
        >>> result = run_closeness_3d_prediction("sequences.txt", "3d_maps/", visualize=True)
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
    requested_output = kwargs.pop("output_file", None)
    config = {**DEFAULT_CONFIG, **(config or {})}
    if explicit is not None:
        config["use_mock_mode"] = explicit
    config.update(kwargs)

    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    # Setup output directory
    if output_dir is None and requested_output:
        output_dir = Path(requested_output).expanduser().resolve().parent
    elif output_dir is None:
        output_dir = Path(f"results/3d_closeness_{input_file.stem}").resolve()
    else:
        output_dir = Path(output_dir).expanduser().resolve()
    if requested_output is not None:
        requested_output = Path(requested_output).expanduser().resolve()

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Processing RNA sequences from: {input_file}")
    print(f"Output directory: {output_dir}")
    print(f"Device: {config['device']}")
    print(f"Visualization: {config['visualize']}")

    # Load sequences for analysis
    sequences = load_sequences(input_file)
    print(f"Loaded {len(sequences)} sequences")

    if not sequences:
        raise ValueError("No sequences found in input file")

    # Display sequence info
    for i, seq in enumerate(sequences, 1):
        print(f"  Sequence {i}: Length {len(seq)}")

    use_mock_mode = config.get("use_mock_mode", False)
    success = False
    result_files = {}

    if not use_mock_mode:
        try:
            print("Attempting real ERNIE-RNA 3D closeness prediction...")
            success = run_real_prediction(
                input_file, output_dir,
                config['device'], config['visualize']
            )

            if success:
                # Scan output directory for generated files
                found_maps = {
                    path.name: path
                    for path in output_dir.glob("*_closeness_pred.npy")
                }
                map_files = [
                    found_maps[f"{name}_closeness_pred.npy"]
                    for name in input_record_names(input_file)
                    if f"{name}_closeness_pred.npy" in found_maps
                ]
                map_files.extend(
                    path
                    for name, path in sorted(found_maps.items())
                    if path not in map_files
                )
                viz_files = list(output_dir.glob("*_closeness_pred.png"))

                result_files = {
                    "closeness_maps": [str(f) for f in map_files],
                    "visualizations": [str(f) for f in viz_files]
                }
                if not map_files:
                    raise RuntimeError("Real 3D closeness prediction produced no maps")
                result_files["closeness_maps"] = move_requested_map(
                    result_files["closeness_maps"],
                    Path(requested_output) if requested_output else None,
                )
            else:
                raise RuntimeError("Real 3D closeness prediction returned failure")

        except Exception as e:
            raise RuntimeError(f"Real 3D closeness prediction failed: {e}") from e

    if use_mock_mode:
        print("Using mock mode as requested...")
        result_files = create_mock_predictions(sequences, output_dir, config['visualize'])
        result_files["closeness_maps"] = move_requested_map(
            result_files["closeness_maps"], Path(requested_output) if requested_output else None
        )
        print(f"Mock prediction completed! Files in: {output_dir}")

    # Load and analyze results
    analysis = {"sequence_lengths": [], "map_statistics": []}

    for i, map_file in enumerate(result_files["closeness_maps"]):
        if Path(map_file).exists():
            closeness_map = np.load(map_file)
            analysis["sequence_lengths"].append(closeness_map.shape[0])
            analysis["map_statistics"].append({
                "mean": float(np.mean(closeness_map)),
                "std": float(np.std(closeness_map)),
                "min": float(np.min(closeness_map)),
                "max": float(np.max(closeness_map))
            })

    # Prepare result
    result = {
        "prediction_files": result_files,
        "sequences": sequences,
        "analysis": analysis,
        "method": "real" if success and not config.get("use_mock_mode", False) else "mock"
    }

    return {
        "result": result,
        "output_dir": str(output_dir),
        "metadata": {
            "input_file": str(input_file),
            "config": config,
            "num_sequences": len(sequences),
            "prediction_method": result["method"],
            "visualization_enabled": config['visualize']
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
                       help='Input file path containing RNA sequences')
    parser.add_argument('--output', '-o',
                       help='Output directory for 3D closeness predictions')
    parser.add_argument('--config', '-c',
                       help='Config file (JSON format)')
    parser.add_argument('--device',
                       help='Computing device (cpu or cuda:0)')
    parser.add_argument('--visualize', action='store_true',
                       help='Create text visualizations of closeness maps')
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
    if args.visualize:
        overrides['visualize'] = True
    if args.mock_mode:
        overrides['use_mock_mode'] = True
    if args.real_mode:
        overrides['use_mock_mode'] = False

    try:
        # Run 3D closeness prediction
        result = run_closeness_3d_prediction(
            input_file=args.input,
            output_dir=args.output,
            config=config,
            **overrides
        )

        print(f"\n✅ Success: Files saved to {result.get('output_dir')}")

        # Print summary
        metadata = result['metadata']
        pred_files = result['result']['prediction_files']
        analysis = result['result']['analysis']

        print(f"\nProcessed {metadata['num_sequences']} sequences")
        print(f"Method: {metadata['prediction_method']}")
        print(f"Closeness maps: {len(pred_files['closeness_maps'])}")
        if metadata['visualization_enabled']:
            print(f"Visualizations: {len(pred_files['visualizations'])}")

        # Show statistics
        if analysis['map_statistics']:
            print(f"\nCloseness Map Statistics:")
            for i, stats in enumerate(analysis['map_statistics'], 1):
                print(f"  Sequence {i} ({analysis['sequence_lengths'][i-1]}x{analysis['sequence_lengths'][i-1]}): "
                      f"mean={stats['mean']:.3f}, std={stats['std']:.3f}")

        return result

    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
