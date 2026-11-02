#!/usr/bin/env python3
"""
Script: rna_embedding_extraction.py
Description: Extract RNA sequence embeddings using ERNIE-RNA model

Original Use Case: examples/use_case_1_rna_embedding.py
Dependencies Removed: Inlined sequence conversion, simplified model loading

Usage:
    python scripts/rna_embedding_extraction.py --input <input_file> --output <output_file>

Example:
    python scripts/rna_embedding_extraction.py --input examples/data/test_seqs.txt --output results/embeddings.npz
"""

# ==============================================================================
# Minimal Imports (only essential packages)
# ==============================================================================
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Union, Optional, Dict, Any, List, Tuple

# Essential scientific packages
import numpy as np

try:
    from lib.config import load_config
    from lib.parsers import parse_sequences
    from lib.runtime import model_python, upstream_env
except ImportError:
    from scripts.lib.config import load_config
    from scripts.lib.parsers import parse_sequences
    from scripts.lib.runtime import model_python, upstream_env

# ==============================================================================
# Configuration (extracted from use case)
# ==============================================================================
DEFAULT_CONFIG = {
    "embedding_dim": 768,
    "max_sequence_length": 1022,
    "num_attention_heads": 12,
    "checkpoint_path": "./checkpoint/ERNIE-RNA_checkpoint/",
    "model_filename": "ERNIE-RNA_pretrain.pt",
    "device": "cpu",
    "layer_idx_emb": 11,
    "layer_idx_attn": 11,
    "head_idx_attn": 12,
    "use_mock_mode": True  # Default to mock when models not available
}

# RNA nucleotide to index mapping
RNA_VOCAB = {
    'A': 5, 'a': 5,
    'C': 7, 'c': 7,
    'G': 4, 'g': 4,
    'T': 6, 't': 6, 'U': 6, 'u': 6,
    'N': 3  # Unknown nucleotide
}

# ==============================================================================
# Inlined Utility Functions (simplified from repo)
# ==============================================================================
def load_sequences(file_path: Path) -> List[str]:
    """Load RNA sequences from plain text or a FASTA file."""
    return [sequence for _, sequence in parse_sequences(file_path)]

def save_embeddings(data: Dict[str, Any], file_path: Path) -> None:
    """Save embeddings to NPZ file. Simplified from repo/utils/io.py"""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(str(file_path), **data)

def seq_to_index(sequences: List[str]) -> Tuple[np.ndarray, List[int]]:
    """
    Convert RNA sequences to numerical indices for model input.
    Inlined from use case with improvements.

    Args:
        sequences: List of RNA sequences as strings

    Returns:
        tuple: (rna_index array, sequence lengths)
    """
    rna_len_lst = [len(seq) for seq in sequences]
    max_len = max(rna_len_lst)

    if max_len > DEFAULT_CONFIG["max_sequence_length"]:
        raise ValueError(f"Maximum sequence length is {DEFAULT_CONFIG['max_sequence_length']}, got {max_len}")

    seq_nums = len(sequences)
    rna_index = np.ones((seq_nums, max_len + 2))  # +2 for CLS and EOS tokens

    for i, sequence in enumerate(sequences):
        # Add CLS token at position 0
        rna_index[i, 0] = 0

        # Convert nucleotides to indices
        for j, nucleotide in enumerate(sequence):
            rna_index[i, j + 1] = RNA_VOCAB.get(nucleotide, RNA_VOCAB['N'])

        # Add EOS token
        rna_index[i, rna_len_lst[i] + 1] = 2

    return rna_index, rna_len_lst

def create_mock_embeddings(sequences: List[str], config: Dict[str, Any]) -> Dict[str, Any]:
    """Create realistic mock embeddings for demonstration."""
    num_seqs = len(sequences)
    max_len = max(len(seq) for seq in sequences) if sequences else 0
    embedding_dim = config["embedding_dim"]
    num_heads = config["num_attention_heads"]

    # Set random seed for reproducible mock data
    np.random.seed(42)

    mock_results = {
        'cls_embeddings': np.random.randn(num_seqs, embedding_dim).astype(np.float32),
        'token_embeddings': np.random.randn(num_seqs, max_len + 2, embedding_dim).astype(np.float32),
        'attention_maps': np.random.rand(num_seqs, num_heads, max_len + 2, max_len + 2).astype(np.float32),
        'sequence_lengths': [len(seq) for seq in sequences],
        'sequences': sequences
    }

    return mock_results


def select_embeddings(result: Dict[str, Any], embedding_type: str) -> Dict[str, Any]:
    """Return only the requested representation while preserving metadata."""
    mapping = {
        "cls": "cls_embeddings",
        "sequence": "token_embeddings",
        "attention": "attention_maps",
    }
    if embedding_type not in mapping:
        raise ValueError(
            f"embedding_type must be one of {sorted(mapping)}, got {embedding_type!r}"
        )
    field = mapping[embedding_type]
    selected = {
        field: result[field],
        "sequence_lengths": result["sequence_lengths"],
        "sequences": result["sequences"],
        "embedding_type": embedding_type,
    }
    return selected

def get_repo_script_path() -> Path:
    """Get the pinned upstream embedding script."""
    repo_path = Path(__file__).parent.parent / "repo" / "ERNIE-RNA" / "extract_embedding.py"
    if not repo_path.is_file():
        raise FileNotFoundError(f"Repo script not found: {repo_path}")
    return repo_path


def run_real_prediction(
    input_file: Path,
    output_dir: Path,
    config: Dict[str, Any],
) -> bool:
    """Run the upstream embedding CLI with its documented arguments."""
    checkpoint_path = Path(config["checkpoint_path"]).expanduser().resolve()
    model_path = checkpoint_path / config["model_filename"]
    if not model_path.is_file():
        raise FileNotFoundError(f"Real embedding model not found: {model_path}")

    device = config.get("device", "cpu")
    script_path = get_repo_script_path()
    normalized_input = tempfile.NamedTemporaryFile(
        mode="w",
        suffix=".txt",
        prefix="ernierna_embedding_",
        delete=False,
    )
    try:
        normalized_input.write("\n".join(load_sequences(input_file)))
        normalized_input.write("\n")
        normalized_input.close()
        cmd = [
            model_python(),
            str(script_path),
            "--seqs_path", normalized_input.name,
            "--save_path", str(output_dir) + os.sep,
            "--ernie_rna_pretrained_checkpoint", str(model_path.resolve()),
            "--device", "0" if str(device).startswith("cuda") else "-1",
            "--layer_idx_emb", str(config.get("layer_idx_emb", 11)),
            "--layer_idx_attn", str(config.get("layer_idx_attn", 11)),
            "--head_idx_attn", str(config.get("head_idx_attn", 12)),
        ]
        print(f"Running command: {' '.join(cmd)}")
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            cwd=str(script_path.parent),
            env=upstream_env(script_path),
        )
    finally:
        Path(normalized_input.name).unlink(missing_ok=True)
    if result.stdout:
        print(result.stdout)
    return True


def normalize_real_embeddings(
    cls_embeddings: np.ndarray,
    token_embeddings: np.ndarray,
    attention_maps: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Normalize upstream all-layer outputs to the public mock-compatible ranks."""
    cls_embeddings = np.asarray(cls_embeddings)
    if cls_embeddings.ndim == 3:
        cls_embeddings = cls_embeddings[:, -1, :]
    if cls_embeddings.ndim != 2:
        raise ValueError(f"Unexpected CLS embedding shape: {cls_embeddings.shape}")

    token_embeddings = np.asarray(token_embeddings)
    if token_embeddings.ndim == 4:
        token_embeddings = token_embeddings[:, -1, :, :]
    if token_embeddings.ndim != 3:
        raise ValueError(f"Unexpected token embedding shape: {token_embeddings.shape}")

    attention_maps = np.asarray(attention_maps)
    if attention_maps.ndim == 5:
        attention_maps = attention_maps[:, -1, :, :, :]
    if attention_maps.ndim == 4 and attention_maps.shape[1] != 12:
        layer_count, remainder = divmod(attention_maps.shape[1], 12)
        if remainder or layer_count == 0:
            raise ValueError(f"Unexpected attention map shape: {attention_maps.shape}")
        attention_maps = attention_maps.reshape(
            attention_maps.shape[0],
            layer_count,
            12,
            attention_maps.shape[2],
            attention_maps.shape[3],
        )[:, -1, :, :, :]
    if attention_maps.ndim != 4 or attention_maps.shape[1] != 12:
        raise ValueError(f"Unexpected attention map shape: {attention_maps.shape}")

    return tuple(
        array.astype(np.float32, copy=False)
        for array in (cls_embeddings, token_embeddings, attention_maps)
    )

# ==============================================================================
# Core Function (main logic extracted from use case)
# ==============================================================================
def run_rna_embedding_extraction(
    input_file: Union[str, Path],
    output_file: Optional[Union[str, Path]] = None,
    config: Optional[Dict[str, Any]] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Main function for RNA embedding extraction.

    Args:
        input_file: Path to input file containing RNA sequences (one per line)
        output_file: Path to save output embeddings (optional)
        config: Configuration dict (uses DEFAULT_CONFIG if not provided)
        **kwargs: Override specific config parameters

    Returns:
        Dict containing:
            - result: Extracted embeddings and features
            - output_file: Path to output file (if saved)
            - metadata: Execution metadata

    Example:
        >>> result = run_rna_embedding_extraction("sequences.txt", "embeddings.npz")
        >>> print(result['output_file'])
    """
    # Setup
    input_file = Path(input_file)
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
    if output_file is not None:
        output_file = Path(output_file).expanduser().resolve()

    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    print(f"Processing RNA sequences from: {input_file}")
    print(f"Using device: {config['device']}")

    # Load input sequences
    sequences = load_sequences(input_file)
    print(f"Loaded {len(sequences)} sequences")

    if not sequences:
        raise ValueError("No sequences found in input file")

    # Check if model is available or use mock mode
    checkpoint_path = config["checkpoint_path"]
    model_path = Path(checkpoint_path) / config["model_filename"]

    use_mock_mode = config.get("use_mock_mode", False)
    if not model_path.exists() and not use_mock_mode:
        raise FileNotFoundError(
            f"Model not found for real embedding extraction: {model_path}"
        )

    if not model_path.exists() or use_mock_mode:
        print(f"Warning: Model not found at {model_path}")
        print("Using mock mode to demonstrate workflow...")

        # Create mock embeddings
        result = create_mock_embeddings(sequences, config)

        print("Mock embeddings created successfully!")
        print(f"CLS embeddings shape: {result['cls_embeddings'].shape}")
        print(f"Token embeddings shape: {result['token_embeddings'].shape}")
        print(f"Attention maps shape: {result['attention_maps'].shape}")

    else:
        # Real model processing
        print("Loading ERNIE-RNA model...")
        try:
            real_output_dir = (
                output_file.parent
                if output_file
                else Path(f"results/embeddings_{input_file.stem}").resolve()
            )
            real_output_dir.mkdir(parents=True, exist_ok=True)
            run_real_prediction(input_file, real_output_dir, config)
            cls_embeddings = np.load(real_output_dir / "cls_embedding.npy")
            token_embeddings = np.load(real_output_dir / "all_embedding.npy")
            attention_maps = np.load(real_output_dir / "attnmap.npy")
            cls_embeddings, token_embeddings, attention_maps = normalize_real_embeddings(
                cls_embeddings,
                token_embeddings,
                attention_maps,
            )
            result = {
                'cls_embeddings': cls_embeddings,
                'token_embeddings': token_embeddings,
                'attention_maps': attention_maps,
                'sequence_lengths': [len(seq) for seq in sequences],
                'sequences': sequences
            }
            print("Real feature extraction completed successfully!")

        except Exception as e:
            raise RuntimeError(f"Real embedding extraction failed: {e}") from e

    # Save output if requested
    output_path = None
    if output_file:
        output_path = Path(output_file)
        result = select_embeddings(result, config.get("embedding_type", "cls"))
        save_embeddings(result, output_path)
        print(f"Embeddings saved to: {output_path}")

    return {
        "result": result,
        "output_file": str(output_path) if output_path else None,
        "metadata": {
            "input_file": str(input_file),
            "config": config,
            "num_sequences": len(sequences),
            "sequence_lengths": [len(seq) for seq in sequences]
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
                       help='Output file path for embeddings (.npz format)')
    parser.add_argument('--config', '-c',
                       help='Config file (JSON format)')
    parser.add_argument('--device',
                       help='Computing device (cpu or cuda:0)')
    parser.add_argument('--checkpoint',
                       help='Path to ERNIE-RNA checkpoint directory')
    parser.add_argument(
        '--embedding-type',
        choices=('cls', 'sequence', 'attention'),
        help='Embedding representation to persist',
    )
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
    if args.checkpoint:
        overrides['checkpoint_path'] = args.checkpoint
    if args.embedding_type:
        overrides['embedding_type'] = args.embedding_type
    if args.mock_mode:
        overrides['use_mock_mode'] = True
    if args.real_mode:
        overrides['use_mock_mode'] = False

    try:
        # Run embedding extraction
        result = run_rna_embedding_extraction(
            input_file=args.input,
            output_file=args.output,
            config=config,
            **overrides
        )

        print(f"\n✅ Success: {result.get('output_file', 'Embeddings extracted')}")

        # Print summary
        metadata = result['metadata']
        print(f"\nProcessed {metadata['num_sequences']} sequences")
        print(f"Sequence lengths: {metadata['sequence_lengths']}")

        return result

    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
