"""
Shared utilities for ERNIE-RNA MCP scripts.

This library contains common functions extracted from the repo to minimize dependencies.
"""

from .io import load_sequences, save_results
from .parsers import read_fasta, parse_sequences
from .utils import validate_nucleotides, create_output_directory
from .config import load_config, flatten_config

__all__ = [
    'load_sequences',
    'save_results',
    'read_fasta',
    'parse_sequences',
    'validate_nucleotides',
    'create_output_directory',
    'load_config',
    'flatten_config',
]
