# ERNIE-RNA MCP

> MCP server for RNA analysis using ERNIE-RNA models - Extract embeddings, predict secondary structures, analyze 3D closeness, and evaluate translation efficiency

## Table of Contents
- [Overview](#overview)
- [Installation](#installation)
- [Local Usage (Scripts)](#local-usage-scripts)
- [MCP Server Installation](#mcp-server-installation)
- [Using with Claude Code](#using-with-claude-code)
- [Using with Gemini CLI](#using-with-gemini-cli)
- [Available Tools](#available-tools)
- [Examples](#examples)
- [Troubleshooting](#troubleshooting)
- [Verification Status](#verification-status)

## Overview

The ERNIE-RNA MCP server provides comprehensive RNA analysis capabilities through both direct script execution and Model Context Protocol (MCP) integration. It leverages the ERNIE-RNA language model for structure-aware RNA sequence analysis.

### Features
- **RNA Sequence Embedding Extraction** - Generate embeddings (CLS, token-level, attention maps)
- **Secondary Structure Prediction** - Predict RNA structures using multiple training datasets
- **3D Closeness Prediction** - Analyze spatial relationships between nucleotides
- **Mean Ribosome Loading (MRL) Prediction** - Evaluate translation efficiency for 5' UTR sequences
- **Batch Processing** - Handle multiple files in parallel
- **Job Management** - Track long-running tasks with status monitoring

### Directory Structure
```
./
├── README.md               # This file
├── env/                    # Main MCP environment (Python 3.10)
├── env_py39/               # Legacy ERNIE-RNA environment (Python 3.9)
├── src/
│   ├── server.py           # MCP server
│   └── jobs/               # Job management system
├── scripts/
│   ├── rna_embedding_extraction.py      # RNA embedding extraction
│   ├── secondary_structure_prediction.py # RNA secondary structure
│   ├── closeness_3d_prediction.py       # 3D closeness analysis
│   ├── mrl_prediction.py                # Mean Ribosome Loading
│   └── lib/                             # Shared utilities
├── examples/
│   └── data/               # Demo data for testing
│       ├── test_seqs.txt               # General RNA sequences
│       ├── MRL_data/seqs.fasta         # 5' UTR sequences
│       └── ss_prediction/*.fasta       # Secondary structure test data
├── configs/                # Configuration files
├── run_server.sh           # MCP server wrapper script
└── repo/                   # Original ERNIE-RNA repository
```

---

## Installation

### Prerequisites
- Conda or Mamba (mamba recommended for faster installation)
- Python 3.10+
- Linux/Unix environment

### Quick Setup

The easiest way to set up the environment is using the provided setup script:

```bash
cd ernierna_mcp

# Choose one:
bash quick_setup.sh

# Or download the five core model checkpoints during setup (~2 GB)
bash quick_setup.sh --with-checkpoints
```

This creates the Python 3.10 MCP control environment. When mamba or conda is
available, it also creates `./env_py39` for real-model inference. If neither is
available, mock mode works but real-model calls require the legacy environment
described under Manual Installation. Missing ignored assets are bootstrapped
from the pinned upstream repository through `scripts/bootstrap_assets.py`.

### Manual Installation (Alternative)

If you prefer manual installation:

```bash
# Materialize the pinned upstream repository if it is not present
python3 scripts/bootstrap_assets.py upstream

# Create main MCP environment
mamba create -p ./env python=3.10 -y
mamba activate ./env

# Create legacy ERNIE-RNA environment (Python 3.9 for model compatibility)
mamba env create -f repo/ERNIE-RNA/environment.yml -p ./env_py39 -y

# Install MCP dependencies
pip install -r requirements.lock

# Optional: download and verify core model checkpoints
python scripts/bootstrap_assets.py checkpoints --core

# Offline mirror alternative
python scripts/bootstrap_assets.py checkpoints --core \
  --source-dir /path/to/checkpoint-downloads
```

---

## Local Usage (Scripts)

You can use the scripts directly without MCP for local processing.

For real-mode commands, keep the control environment active but point model
subprocesses at the legacy interpreter:

```bash
mamba activate ./env
export ERNIERNA_MODEL_PYTHON="$(pwd)/env_py39/bin/python"
export ERNIERNA_JOB_PYTHON="$ERNIERNA_MODEL_PYTHON"
```

### Available Scripts

| Script | Description | Example |
|--------|-------------|---------|
| `scripts/rna_embedding_extraction.py` | Extract RNA embeddings (CLS, token-level, attention maps) | See below |
| `scripts/secondary_structure_prediction.py` | Predict RNA secondary structure using various datasets | See below |
| `scripts/closeness_3d_prediction.py` | Predict 3D closeness/distance maps for RNA sequences | See below |
| `scripts/mrl_prediction.py` | Predict Mean Ribosome Loading for 5' UTR sequences | See below |

### Script Examples

#### RNA Embedding Extraction

```bash
# Activate environment
mamba activate ./env

# Run script
python scripts/rna_embedding_extraction.py \
  --input examples/data/test_seqs.txt \
  --output results/embeddings.npz \
  --config configs/rna_embedding_config.json \
  --device cuda:0 --real-mode
```

**Parameters:**
- `--input, -i`: Plain-text or FASTA file with RNA sequences (required)
- `--output, -o`: Output path for embeddings (.npz file) (default: input.npz)
- `--config, -c`: Configuration file (optional)
- `--embedding-type`: Type of embeddings ('cls', 'sequence', 'attention') (default: cls)
- `--mock-mode`: Use mock mode for testing without models

#### Secondary Structure Prediction

```bash
python scripts/secondary_structure_prediction.py \
  --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta \
  --output results/structures \
  --dataset bpRNA-1m \
  --device cuda:0 --real-mode
```

**Parameters:**
- `--input, -i`: FASTA file with RNA sequences (required)
- `--output, -o`: Output directory for .ct files (default: input directory)
- `--dataset`: Training dataset (bpRNA-1m, RNA3DB, RNAStralign, RIVAS, bpRNA-new, bpRNA-1m_RNAstralign)
- `--mock-mode`: Use mock mode for testing

#### 3D Closeness Prediction

```bash
python scripts/closeness_3d_prediction.py \
  --input examples/data/test_seqs.txt \
  --output results/3d_maps \
  --visualize \
  --device cuda:0 --real-mode
```

**Parameters:**
- `--input, -i`: File with RNA sequences (.txt or .fasta) (required)
- `--output, -o`: Output directory for distance maps (.npy files) (default: input directory)
- `--visualize`: Generate text visualizations (statistical summaries)
- `--mock-mode`: Use mock mode for testing

#### MRL Prediction

```bash
python scripts/mrl_prediction.py \
  --input examples/data/MRL_data/seqs.fasta \
  --output results/mrl_predictions \
  --device cuda:0 --real-mode
```

**Parameters:**
- `--input, -i`: FASTA file with 5' UTR sequences (required)
- `--output, -o`: Output directory for predictions (default: input directory)
- `--mock-mode`: Use mock mode for testing

---

## MCP Server Installation

### Option 1: Manual Installation for Claude Code (Recommended)

```bash
# Add MCP server to Claude Code
claude mcp add ERNIE-RNA -- "$(pwd)/run_server.sh"

# Verify installation
claude mcp list
```

### Option 2: Using fastmcp

The FastMCP Claude installer requires `uv` on `PATH`.

```bash
fastmcp install claude-code src/server.py --name ERNIE-RNA \
  --python 3.10 \
  --with-requirements requirements.lock \
  --env "PYTHONPATH=$(pwd)"

# Append these two options only after env_py39 has been created:
#   --env "ERNIERNA_MODEL_PYTHON=$(pwd)/env_py39/bin/python" \
#   --env "ERNIERNA_JOB_PYTHON=$(pwd)/env_py39/bin/python"
```

### Option 3: Configure in settings.json

Add to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "ERNIE-RNA": {
      "command": "/path/to/ernierna_mcp/run_server.sh"
    }
  }
}
```

---

## Using with Claude Code

After installing the MCP server, you can use it directly in Claude Code.

### Quick Start

```bash
# Start Claude Code
claude
```

### Example Prompts

The prompts below use `mock_mode=true` so they run without model checkpoints.
Remove that argument when you want real ERNIE-RNA inference.

#### Tool Discovery
```
What tools are available from ERNIE-RNA?
```

#### Basic Usage
```
Use extract_rna_embeddings with input file @examples/data/test_seqs.txt and mock_mode=true for a smoke test
```

#### With Configuration
```
Run predict_mrl on @examples/data/MRL_data/seqs.fasta using config @configs/mrl_prediction_config.json and mock_mode=true for a smoke test
```

#### Long-Running Tasks (Submit API)
```
Submit submit_secondary_structure_prediction for @examples/data/ss_prediction/bpRNA-1m_testseqs.fasta with mock_mode=true for a smoke test
Then check the job status
```

#### Batch Processing
```
Process these files in batch using submit_batch_rna_embeddings with mock_mode=true for a smoke test:
- @examples/data/test_seqs.txt
- @examples/data/MRL_data/seqs.fasta
```

### Using @ References

In Claude Code, use `@` to reference files and directories:

| Reference | Description |
|-----------|-------------|
| `@examples/data/test_seqs.txt` | Reference a specific file |
| `@configs/rna_embedding_config.json` | Reference a config file |
| `@results/` | Reference output directory |

---

## Using with Gemini CLI

### Configuration

Add to `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "ERNIE-RNA": {
      "command": "/path/to/ernierna_mcp/run_server.sh"
    }
  }
}
```

### Example Prompts

```bash
# Start Gemini CLI
gemini

# Example prompts (same as Claude Code)
> What tools are available?
> Use extract_rna_embeddings with file examples/data/test_seqs.txt
```

---

## Available Tools

### Quick Operations (Sync API)

These tools return results immediately (< 15 seconds):

| Tool | Description | Parameters |
|------|-------------|------------|
| `extract_rna_embeddings` | Extract RNA sequence embeddings | `input_file`, `output_file`, `embedding_type`, `mock_mode` |
| `predict_mrl` | Predict Mean Ribosome Loading | `input_file`, `output_file`, `mock_mode` |
| `predict_3d_closeness` | Generate 3D closeness maps | `input_file`, `output_file`, `visualization`, `mock_mode` |
| `predict_secondary_structure` | RNA secondary structure prediction | `input_file`, `output_dir`, `dataset`, `mock_mode` |

### Long-Running Tasks (Submit API)

These tools return a job_id for tracking (> 10 minutes):

| Tool | Description | Parameters |
|------|-------------|------------|
| `submit_secondary_structure_prediction` | Submit structure prediction job | `input_file`, `output_dir`, `dataset`, `job_name`, `mock_mode` |

### Batch Processing Tools

| Tool | Description | Input Types |
|------|-------------|-------------|
| `submit_batch_rna_embeddings` | Batch RNA embedding extraction | Multiple .txt/.fasta files |
| `submit_batch_mrl_prediction` | Batch MRL prediction | Multiple .fasta files |
| `submit_batch_3d_closeness` | Batch 3D closeness prediction | Multiple .txt/.fasta files |
| `submit_batch_secondary_structure` | Batch secondary structure prediction | Multiple .fasta files |

### Job Management Tools

| Tool | Description |
|------|-------------|
| `get_job_status` | Check job progress |
| `get_job_result` | Get results when completed |
| `get_job_log` | View execution logs |
| `cancel_job` | Cancel running job |
| `list_jobs` | List all jobs |
| `cleanup_old_jobs` | Clean up old completed jobs |

### Utility Tools

| Tool | Description |
|------|-------------|
| `list_example_files` | List available example data files |
| `get_tool_info` | Get information about all tools |

---

## Examples

### Example 1: RNA Sequence Embedding Extraction

**Goal:** Extract sequence-level embeddings for downstream analysis

**Using Script:**
```bash
python scripts/rna_embedding_extraction.py \
  --input examples/data/test_seqs.txt \
  --output results/example1/embeddings.npz \
  --embedding-type cls \
  --device cuda:0 --real-mode
```

**Using MCP (in Claude Code):**
```
Use extract_rna_embeddings to process @examples/data/test_seqs.txt and save embeddings to results/example1/embeddings.npz with embedding_type "cls" and mock_mode=true for a smoke test
```

**Expected Output:**
- `cls`: `(num_sequences, 768)`
- `sequence`: `(num_sequences, max_length + 2, 768)`
- `attention`: `(num_sequences, 12, max_length + 2, max_length + 2)`
- Real inference uses the final transformer layer; mock and real modes share
  these ranks and `float32` arrays.
- NPZ archive with embeddings and sequence metadata

### Example 2: Secondary Structure Prediction

**Goal:** Predict RNA secondary structure using bpRNA-1m dataset

**Using Script:**
```bash
python scripts/secondary_structure_prediction.py \
  --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta \
  --output results/structures \
  --dataset bpRNA-1m \
  --device cuda:0 --real-mode
```

**Using MCP (in Claude Code):**
```
Run predict_secondary_structure on @examples/data/ss_prediction/bpRNA-1m_testseqs.fasta with dataset "bpRNA-1m", save to results/structures, and use mock_mode=true for a smoke test
```

**Expected Output:**
- CT format files with predicted secondary structures
- Both fine-tuned and zero-shot predictions
- Sequence analysis and file location summaries

### Example 3: Batch Processing

**Goal:** Process multiple files at once

**Using Script:**
```bash
for f in examples/data/ss_prediction/*.fasta; do
  python scripts/secondary_structure_prediction.py \
    --input "$f" --output results/batch/ --device cuda:0 --real-mode
done
```

**Using MCP (in Claude Code):**
```
Submit batch processing for all FASTA files in @examples/data/ss_prediction/ using submit_batch_secondary_structure with mock_mode=true for a smoke test
```

**Expected Output:**
- Batch job submission with job_id for tracking
- Individual results for each processed file
- Batch summary with processing status

---

## Demo Data

The `examples/data/` directory contains sample data for testing:

| File | Description | Use With |
|------|-------------|----------|
| `test_seqs.txt` | 2 sample RNA sequences (124, 75 nucleotides) | `extract_rna_embeddings`, `predict_3d_closeness` |
| `MRL_data/seqs.fasta` | 2 sample 5' UTR sequences for MRL testing | `predict_mrl` |
| `ss_prediction/bpRNA-1m_testseqs.fasta` | Test sequences from bpRNA-1m dataset | `predict_secondary_structure` |
| `ss_prediction/rna3db_testseqs.fasta` | RNA3DB test sequences | `predict_secondary_structure` |
| `ss_prediction/bpRNA-new_testseqs.fasta` | Novel RNA family test sequences | `predict_secondary_structure` |

---

## Configuration Files

The `configs/` directory contains configuration templates:

| Config | Description | Key Parameters |
|--------|-------------|---------------|
| `rna_embedding_config.json` | RNA embedding extraction settings | `embedding_dim: 768`, `max_sequence_length: 1022`, `num_attention_heads: 12` |
| `secondary_structure_config.json` | Secondary structure prediction datasets | `supported_datasets`, `output_formats`, `prediction_modes` |
| `closeness_3d_config.json` | 3D closeness prediction and visualization | `visualization_options`, `distance_thresholds` |
| `mrl_prediction_config.json` | MRL model and output settings | `model_paths`, `scaler_settings`, `output_formats` |
| `default_config.json` | Shared defaults across all scripts | `device: "cpu"`, `use_mock_mode: true`, `output_base_dir: "./results"` |

### Config Example

```json
{
  "model": {
    "embedding_dim": 768,
    "max_sequence_length": 1022,
    "num_attention_heads": 12
  },
  "processing": {
    "device": "cpu",
    "use_mock_mode": false,
    "batch_size": 1
  },
  "output": {
    "format": "npz",
    "include_sequences": true,
    "include_attention": true
  }
}
```

---

## Troubleshooting

### Environment Issues

**Problem:** Environment not found
```bash
# Recreate environments
mamba create -p ./env python=3.10 -y
mamba env create -f repo/ERNIE-RNA/environment.yml -p ./env_py39 -y
mamba activate ./env
pip install 'fastmcp==2.14.7' 'loguru==0.7.3' click pandas 'numpy==1.26.4' 'tqdm==4.66.2'
```

**Problem:** Import errors
```bash
# Verify installation
python -c "from src.server import mcp; print('Server OK')"
```

### MCP Issues

**Problem:** Server not found in Claude Code
```bash
# Check MCP registration
claude mcp list

# Re-add if needed
claude mcp remove ERNIE-RNA
claude mcp add ERNIE-RNA -- "$(pwd)/run_server.sh"
```

**Problem:** Tools not working
```bash
# Test server directly
python -c "
from src.server import mcp
print(f'Server has {len(mcp._tool_manager._tools)} tools')
"
```

### Job Issues

**Problem:** Job stuck in pending
```bash
# Check job directory
ls -la jobs/

# View job log
cat jobs/<job_id>/job.log
```

**Problem:** Job failed
```
Use get_job_log with job_id "<job_id>" and tail 100 to see error details
```

### Mock Mode vs Real Mode

**Problem:** Want to use real models instead of mock mode
1. Run `python scripts/bootstrap_assets.py checkpoints --core` (or `--all`)
2. The script verifies SHA-256 and installs models in `./checkpoint/`
3. Set `mock_mode: false` in tool calls or config files

**Problem:** Models not found
- Synchronous tools and the batch embedding/MRL/3D tools default to
  `mock_mode=true`.
- `submit_secondary_structure_prediction` and
  `submit_batch_secondary_structure` default to real mode
  (`mock_mode=false`); pass `mock_mode=true` explicitly for a no-model smoke
  test.
- Real models provide actual ERNIE-RNA predictions when the legacy environment
  and checkpoints are available.

---

## Development

### Running Tests

```bash
# Activate environment
mamba activate ./env

# Run MCP server tests
python test_mcp_tools.py

# Run script tests
bash test_scripts.sh
```

### Starting Dev Server

```bash
# Run MCP server in development mode
mamba activate ./env
PYTHONPATH="$(pwd)" python src/server.py

# Or use FastMCP dev mode
PYTHONPATH="$(pwd)" fastmcp dev src/server.py
```

### Checking Installation

```bash
# Test server import
mamba run -p ./env python -c "from src.server import mcp; print('Server OK')"

# Test legacy environment
mamba run -p ./env_py39 python -c "import torch; import fairseq; print('Legacy environment OK')"

# Check tool count
mamba run -p ./env python -c "from src.server import mcp; print(f'{len(list(mcp._tool_manager._tools))} tools loaded')"
```

---

## Verification Status

The latest repository-local acceptance summary is in
[`ACCEPTANCE_STATUS.md`](ACCEPTANCE_STATUS.md). It records the tested real-model
paths, current tool count, regression result, and explicitly marked
client/auxiliary limitations.

---

## License

Based on the original ERNIE-RNA project. See original repository for license details.

## Credits

Based on [ERNIE-RNA](https://github.com/Bruce-Lee-LY/ERNIE-RNA) - RNA Language Model with Structure-enhanced Representations
