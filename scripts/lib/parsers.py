"""Shared parsers for MCP scripts."""
from pathlib import Path
from typing import List, Tuple, Union
import re


_VALID_NUCLEOTIDES = re.compile(r"^[ACGTUN]+$")


def _validate_record(name: str, sequence: str) -> None:
    if not name:
        raise ValueError("FASTA record has an empty name")
    if not sequence:
        raise ValueError(f"FASTA record '{name}' has an empty sequence")
    if not _VALID_NUCLEOTIDES.fullmatch(sequence):
        raise ValueError(f"FASTA record '{name}' contains invalid RNA nucleotides")


def read_fasta(file_path: Union[str, Path]) -> List[Tuple[str, str]]:
    """
    Read FASTA file and return sequences with their names.

    Args:
        file_path: Path to FASTA file

    Returns:
        list: List of tuples (name, sequence)
    """
    sequences = []
    seen_names = set()
    with open(file_path, 'r') as f:
        current_name = None
        current_seq = ""

        for line in f:
            line = line.strip()
            if line.startswith('>'):
                if current_name is not None:
                    _validate_record(current_name, current_seq)
                    sequences.append((current_name, current_seq))
                current_name = line[1:]  # Remove '>' character
                if current_name in seen_names:
                    raise ValueError(f"Duplicate FASTA record name: {current_name}")
                seen_names.add(current_name)
                current_seq = ""
            elif line:
                current_seq += line.upper()

        # Don't forget the last sequence
        if current_name is not None:
            _validate_record(current_name, current_seq)
            sequences.append((current_name, current_seq))

    if not sequences:
        raise ValueError(f"No FASTA records found in {file_path}")
    return sequences

def parse_sequences(file_path: Union[str, Path]) -> List[Tuple[str, str]]:
    """Parse sequences from file, auto-detecting format."""
    file_path = Path(file_path)

    # Check file extension
    if file_path.suffix.lower() in ['.fasta', '.fa', '.fas']:
        return read_fasta(file_path)

    # Check the first meaningful line so comments/blank lines do not hide FASTA.
    with open(file_path, 'r') as f:
        first_line = ""
        for line in f:
            stripped = line.strip()
            if stripped and not stripped.startswith('#'):
                first_line = stripped
                break

    if first_line.startswith('>'):
        return read_fasta(file_path)

    # Plain text format
    sequences = []
    with open(file_path, 'r') as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if line and not line.startswith('#'):
                name = f"seq_{i}"
                sequence = line.upper()
                _validate_record(name, sequence)
                sequences.append((name, sequence))

    if not sequences:
        raise ValueError(f"No sequences found in {file_path}")
    return sequences
