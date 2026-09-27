"""Shared I/O functions for MCP scripts.

These are extracted and simplified from repo code to minimize dependencies.
"""
from pathlib import Path
from typing import Union, Any, List
import json
import numpy as np

def load_sequences(file_path: Union[str, Path]) -> List[str]:
    """Load RNA sequences from file. Handles both FASTA and plain text."""
    file_path = Path(file_path)

    with open(file_path, 'r') as f:
        content = f.read().strip()

    sequences = []

    # Check if it's FASTA format
    if content.startswith('>'):
        current_seq = ""
        for line in content.split('\n'):
            line = line.strip()
            if line.startswith('>'):
                if current_seq:
                    sequences.append(current_seq.upper())
                current_seq = ""
            elif line:
                current_seq += line

        if current_seq:
            sequences.append(current_seq.upper())
    else:
        # Plain text format
        for line in content.split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                sequences.append(line.upper())

    return sequences

def save_results(data: Any, file_path: Union[str, Path], format_type: str = "auto") -> None:
    """Save results in appropriate format."""
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    if format_type == "auto":
        format_type = file_path.suffix.lower()

    if format_type in ['.npz', 'npz']:
        np.savez_compressed(str(file_path), **data)
    elif format_type in ['.npy', 'npy']:
        np.save(str(file_path), data)
    elif format_type in ['.json', 'json']:
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2, default=str)
    else:
        raise ValueError(f"Unsupported format: {format_type}")

def load_json(file_path: Union[str, Path]) -> dict:
    """Load JSON file."""
    with open(file_path) as f:
        return json.load(f)

def save_json(data: dict, file_path: Union[str, Path]) -> None:
    """Save data to JSON file."""
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, 'w') as f:
        json.dump(data, f, indent=2)