# MCP Scripts

Clean, self-contained scripts extracted from use cases for MCP tool wrapping.

## Design Principles

1. **Minimal Dependencies**: Only essential packages imported (`numpy`, `torch` where needed)
2. **Self-Contained**: Functions inlined where possible, minimal repo dependencies
3. **Configurable**: Parameters in config files, not hardcoded in scripts
4. **MCP-Ready**: Each script has a main function ready for MCP wrapping
5. **Mock Mode**: All scripts work without models for testing/demo purposes

## Scripts Overview

| Script | Description | Repo Dependent | Config |
|--------|-------------|----------------|--------|
| `rna_embedding_extraction.py` | Extract RNA embeddings | Optional (lazy load) | `configs/rna_embedding_config.json` |
| `secondary_structure_prediction.py` | Predict RNA secondary structure | Optional (subprocess) | `configs/secondary_structure_config.json` |
| `closeness_3d_prediction.py` | Predict 3D closeness maps | Optional (subprocess) | `configs/closeness_3d_config.json` |
| `mrl_prediction.py` | Predict Mean Ribosome Loading | Optional (subprocess) | `configs/mrl_prediction_config.json` |

## Usage

### Prerequisites

```bash
# Activate environment (prefer mamba over conda)
mamba activate ./env  # or: conda activate ./env
```

### Basic Usage

```bash
# RNA Embedding Extraction
python scripts/rna_embedding_extraction.py --input examples/data/test_seqs.txt --output results/embeddings.npz

# Secondary Structure Prediction
python scripts/secondary_structure_prediction.py --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta --output results/structures

# 3D Closeness Prediction
python scripts/closeness_3d_prediction.py --input examples/data/test_seqs.txt --output results/3d_maps --visualize

# MRL Prediction
python scripts/mrl_prediction.py --input examples/data/MRL_data/seqs.fasta --output results/mrl_predictions
```

### With Configuration Files

```bash
# Use custom configuration
python scripts/rna_embedding_extraction.py --input FILE --output FILE --config configs/custom.json

# Override specific parameters
python scripts/secondary_structure_prediction.py --input FILE --output DIR --dataset bpRNA-new --device cuda:0
```

### Mock Mode Testing

All scripts support `--mock-mode` for testing without models:

```bash
python scripts/rna_embedding_extraction.py --input examples/data/test_seqs.txt --output test.npz --mock-mode
```

## Script Details

### 1. RNA Embedding Extraction (`rna_embedding_extraction.py`)

**Purpose**: Extract CLS embeddings, token embeddings, and attention maps from RNA sequences using ERNIE-RNA.

**Inputs**:
- Text file with RNA sequences (one per line)
- Optional: Custom configuration

**Outputs**:
- NPZ file containing embeddings and attention maps
- Metadata about sequences and processing

**Key Functions**:
- `run_rna_embedding_extraction(input_file, output_file=None, config=None, **kwargs)`

**CLI Example**:
```bash
python scripts/rna_embedding_extraction.py \\
    --input examples/data/test_seqs.txt \\
    --output results/embeddings.npz \\
    --device cpu
```

### 2. Secondary Structure Prediction (`secondary_structure_prediction.py`)

**Purpose**: Predict RNA secondary structures using different ERNIE-RNA datasets.

**Inputs**:
- FASTA file with RNA sequences
- Dataset selection (bpRNA-1m, RNA3DB, etc.)

**Outputs**:
- CT files for each sequence (fine-tuned and zero-shot predictions)

**Key Functions**:
- `run_secondary_structure_prediction(input_file, output_dir=None, config=None, **kwargs)`

**CLI Example**:
```bash
python scripts/secondary_structure_prediction.py \\
    --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta \\
    --output results/structures \\
    --dataset bpRNA-1m
```

### 3. 3D Closeness Prediction (`closeness_3d_prediction.py`)

**Purpose**: Generate 3D closeness/distance maps for RNA sequences.

**Inputs**:
- Text or FASTA file with RNA sequences
- Optional: Visualization flag

**Outputs**:
- NPY files with closeness matrices
- Optional: Text visualizations with statistics

**Key Functions**:
- `run_closeness_3d_prediction(input_file, output_dir=None, config=None, **kwargs)`

**CLI Example**:
```bash
python scripts/closeness_3d_prediction.py \\
    --input examples/data/test_seqs.txt \\
    --output results/3d_maps \\
    --visualize
```

### 4. MRL Prediction (`mrl_prediction.py`)

**Purpose**: Predict Mean Ribosome Loading for 5' UTR sequences.

**Inputs**:
- FASTA file with 5' UTR sequences

**Outputs**:
- CSV file with MRL scores for each sequence
- Text file with detailed results and statistics

**Key Functions**:
- `run_mrl_prediction(input_file, output_dir=None, config=None, **kwargs)`

**CLI Example**:
```bash
python scripts/mrl_prediction.py \\
    --input examples/data/MRL_data/seqs.fasta \\
    --output results/mrl_predictions
```

## Shared Library

Common functions are in `scripts/lib/`:

### `io.py` - File I/O utilities
- `load_sequences()`: Load RNA sequences from various formats
- `save_results()`: Save results in appropriate format
- `load_json()`, `save_json()`: JSON file handling

### `parsers.py` - Sequence parsing
- `read_fasta()`: Parse FASTA files
- `parse_sequences()`: Auto-detect and parse sequence files

### `utils.py` - General utilities
- `validate_nucleotides()`: Validate RNA sequences
- `create_output_directory()`: Handle output directory creation
- `format_sequence_info()`: Get sequence statistics

## Configuration

Each script supports configuration files in JSON format:

### Example Configuration
```json
{
  "model": {
    "checkpoint_path": "./checkpoint/ERNIE-RNA_checkpoint/",
    "device": "cpu"
  },
  "processing": {
    "use_mock_mode": false,
    "batch_size": 1
  },
  "output": {
    "format": "npz",
    "include_metadata": true
  }
}
```

### Configuration Priority
1. Command-line arguments (highest)
2. Configuration file
3. Script defaults (lowest)

## Mock Mode

All scripts include mock modes that:
- Generate realistic example outputs
- Work without downloading models
- Demonstrate the complete workflow
- Provide test data for downstream development

Mock mode is enabled by:
- Missing model files (automatic fallback)
- `--mock-mode` flag (explicit)
- Configuration setting `"use_mock_mode": true`

## For MCP Wrapping (Step 6)

Each script exports a main function that can be wrapped in MCP:

```python
from scripts.rna_embedding_extraction import run_rna_embedding_extraction

@mcp.tool()
def extract_rna_embeddings(input_file: str, output_file: str = None):
    \"\"\"Extract RNA embeddings using ERNIE-RNA model.\"\"\"
    return run_rna_embedding_extraction(input_file, output_file)
```

## Error Handling

Scripts include robust error handling for:
- Missing input files
- Invalid sequence formats
- Model loading failures
- Output directory creation
- Configuration file errors

## Performance

### Execution Times (Mock Mode)
- RNA Embedding: ~5 seconds
- Secondary Structure: ~10 seconds
- 3D Closeness: ~8 seconds
- MRL Prediction: ~5 seconds

### Memory Usage
All scripts tested successfully in conda environment without memory issues.

## Testing

Test all scripts with example data:

```bash
# Test all scripts
./test_scripts.sh

# Or test individually
python scripts/rna_embedding_extraction.py --input examples/data/test_seqs.txt --output test.npz --mock-mode
python scripts/secondary_structure_prediction.py --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta --output test_structures --mock-mode
python scripts/closeness_3d_prediction.py --input examples/data/test_seqs.txt --output test_3d --visualize --mock-mode
python scripts/mrl_prediction.py --input examples/data/MRL_data/seqs.fasta --output test_mrl --mock-mode
```

## Dependencies

### Essential (Required)
- `numpy`: Scientific computing
- `argparse`, `json`, `pathlib`: Standard library

### Optional (For real models)
- `torch`: PyTorch for deep learning models
- ERNIE-RNA repository code (lazy loaded when needed)

### Removed Dependencies
- Eliminated imports of unused repo modules
- Inlined simple utility functions
- Simplified complex model loading procedures
- Removed dependencies on specific file structures

## Notes

- All scripts are self-contained and can run independently
- Mock modes provide realistic demonstrations without model downloads
- Configuration files make scripts easily customizable
- Scripts are designed for easy MCP tool wrapping
- Error messages are informative and actionable