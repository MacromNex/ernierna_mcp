"""General utilities for MCP scripts."""
from pathlib import Path
from typing import Union, List
import re

def validate_nucleotides(sequence: str) -> bool:
    """Validate that sequence contains only valid RNA nucleotides."""
    valid_chars = set('ACGTUN')  # A, C, G, T/U, N for unknown
    return all(char.upper() in valid_chars for char in sequence)

def create_output_directory(path: Union[str, Path]) -> Path:
    """Create output directory and return Path object."""
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path

def clean_sequence_name(name: str) -> str:
    """Clean sequence name for use as filename."""
    # Remove or replace problematic characters
    name = re.sub(r'[^\w\-_.]', '_', name)
    # Remove multiple underscores
    name = re.sub(r'_+', '_', name)
    # Remove leading/trailing underscores
    name = name.strip('_')
    return name

def format_sequence_info(sequences: List[str]) -> dict:
    """Get summary information about sequences."""
    if not sequences:
        return {}

    lengths = [len(seq) for seq in sequences]

    return {
        'count': len(sequences),
        'total_length': sum(lengths),
        'avg_length': sum(lengths) / len(lengths),
        'min_length': min(lengths),
        'max_length': max(lengths),
        'gc_content': [
            (seq.count('G') + seq.count('C')) / max(len(seq), 1)
            for seq in sequences
        ]
    }

def get_nucleotide_composition(sequence: str) -> dict:
    """Get nucleotide composition of a sequence."""
    sequence = sequence.upper()
    total = len(sequence)

    if total == 0:
        return {'A': 0, 'C': 0, 'G': 0, 'T': 0, 'U': 0, 'N': 0}

    return {
        'A': sequence.count('A') / total,
        'C': sequence.count('C') / total,
        'G': sequence.count('G') / total,
        'T': sequence.count('T') / total,
        'U': sequence.count('U') / total,
        'N': sequence.count('N') / total
    }