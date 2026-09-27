"""Shared parsers for MCP scripts."""
from pathlib import Path
from typing import List, Tuple, Union

def read_fasta(file_path: Union[str, Path]) -> List[Tuple[str, str]]:
    """
    Read FASTA file and return sequences with their names.

    Args:
        file_path: Path to FASTA file

    Returns:
        list: List of tuples (name, sequence)
    """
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

def parse_sequences(file_path: Union[str, Path]) -> List[Tuple[str, str]]:
    """Parse sequences from file, auto-detecting format."""
    file_path = Path(file_path)

    # Check file extension
    if file_path.suffix.lower() in ['.fasta', '.fa', '.fas']:
        return read_fasta(file_path)

    # Check content
    with open(file_path, 'r') as f:
        first_line = f.readline().strip()

    if first_line.startswith('>'):
        return read_fasta(file_path)

    # Plain text format
    sequences = []
    with open(file_path, 'r') as f:
        for i, line in enumerate(f, 1):
            line = line.strip()
            if line and not line.startswith('#'):
                sequences.append((f"seq_{i}", line.upper()))

    return sequences