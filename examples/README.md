# ERNIE-RNA Use Cases Examples

This directory contains standalone Python scripts demonstrating the main use cases of ERNIE-RNA for RNA sequence analysis and function prediction.

## Available Use Cases

### 1. RNA Sequence Embedding (`use_case_1_rna_embedding.py`)
Extract RNA embeddings for downstream tasks like RNA function prediction and structure analysis.

**Features:**
- CLS token embeddings (sequence-level representations)
- Token-level embeddings (position-specific representations)
- Attention maps (structural relationship information)

**Usage:**
```bash
python examples/use_case_1_rna_embedding.py --input examples/data/test_seqs.txt --device cpu
```

### 2. Secondary Structure Prediction (`use_case_2_secondary_structure.py`)
Predict RNA secondary structure using ERNIE-RNA fine-tuned models.

**Features:**
- Multiple training datasets available (bpRNA-1m, RNAStralign, RIVAS, etc.)
- Both fine-tuned and zero-shot predictions
- CT format output for structure visualization

**Usage:**
```bash
python examples/use_case_2_secondary_structure.py --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta --dataset bpRNA-1m --device cpu
```

### 3. 3D Closeness Prediction (`use_case_3_3d_closeness.py`)
Predict RNA 3D closeness maps showing spatial relationships between nucleotides.

**Features:**
- 3D closeness maps between nucleotide pairs
- Optional visualization of closeness matrices
- Based on ERNIE-RNA attention mechanisms

**Usage:**
```bash
python examples/use_case_3_3d_closeness.py --input examples/data/test_seqs.txt --device cpu --visualize
```

### 4. UTR MRL Prediction (`use_case_4_mrl_prediction.py`)
Predict mean ribosome loading (MRL) for 5' UTR RNA sequences as a measure of translation efficiency.

**Features:**
- Translation efficiency prediction for 5' UTR sequences
- CNN-based model fine-tuned on MRL data
- Normalized MRL scores

**Usage:**
```bash
python examples/use_case_4_mrl_prediction.py --input examples/data/MRL_data/seqs.fasta --device cpu
```

## Demo Data

The `data/` directory contains example input files for testing:

- `test_seqs.txt`: Simple RNA sequences for embedding and 3D closeness prediction
- `ss_prediction/`: FASTA files for secondary structure prediction testing
  - `bpRNA-1m_testseqs.fasta`: Test sequences from bpRNA-1m dataset
  - `rna3db_testseqs.fasta`: Test sequences from RNA3DB dataset
  - `bpRNA-new_testseqs.fasta`: Test sequences for novel RNA families
- `MRL_data/seqs.fasta`: 5' UTR sequences for MRL prediction

## Environment Requirements

These scripts require the ERNIE-RNA Python 3.9 environment:

```bash
# Activate the legacy environment for ERNIE-RNA
mamba activate ./env_py39

# Run any of the use case scripts
python examples/use_case_1_rna_embedding.py --help
```

## Model Downloads

Most use cases require downloading pre-trained ERNIE-RNA models:

1. Download models from the [ERNIE-RNA Google Drive](https://drive.google.com/drive/folders/10Yz-sdezhmazzVtrtdBGdzzqK1Z6f-Xv)
2. Extract to `checkpoint/` directory in the project root
3. The expected directory structure:
   ```
   checkpoint/
   ├── ERNIE-RNA_checkpoint/
   │   └── ERNIE-RNA_pretrain.pt
   └── ERNIE-RNA_UTR_MRL_checkpoint/
       ├── ERNIE-RNA-UTR_ML_CNN_checkpoint.pt
       └── scaler.save
   ```

## Use Case Categories

These use cases align with key RNA analysis tasks:

**RNA sequence embedding**: Foundation for all downstream RNA analysis tasks
**Structure-aware RNA representation**: Secondary and 3D structure prediction capabilities
**RNA function prediction**: Translation efficiency (MRL) and functional analysis

Each script is standalone and includes:
- Comprehensive help text and examples
- Input validation and error handling
- Result analysis and visualization options
- Detailed output explanations

## Common Parameters

All scripts support these common parameters:

- `--input`: Input file path (sequences or FASTA)
- `--output`: Output directory or file
- `--device`: Computing device (`cpu` or `cuda:0`)
- `--help`: Show detailed help and usage examples

## Notes

- Scripts automatically handle different input formats (plain text vs FASTA)
- All relative paths are designed to work from the project root directory
- Results include both numerical outputs and human-readable summaries
- Error messages provide guidance for common issues (missing models, invalid inputs, etc.)