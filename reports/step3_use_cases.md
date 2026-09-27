# Step 3: Use Cases Report

## Scan Information
- **Scan Date**: 2025-12-25
- **Filter Applied**: RNA sequence embedding, structure-aware RNA representation, RNA function prediction
- **Python Version**: 3.9.16 (legacy), 3.10.19 (MCP)
- **Environment Strategy**: dual
- **Repository**: ERNIE-RNA (RNA Language Model with Structure-enhanced Representations)

## Use Cases

### UC-001: RNA Sequence Embedding Extraction
- **Description**: Extract RNA sequence embeddings using ERNIE-RNA for downstream analysis tasks
- **Script Path**: `examples/use_case_1_rna_embedding.py`
- **Complexity**: medium
- **Priority**: high
- **Environment**: `./env_py39`
- **Source**: `repo/ERNIE-RNA/extract_embedding.py`, README.md#embedding-extraction

**Inputs:**
| Name | Type | Description | Parameter |
|------|------|-------------|----------|
| input_file | file | Text file with RNA sequences (one per line) | --input, -i |
| checkpoint | path | Path to ERNIE-RNA checkpoint directory | --checkpoint |
| device | string | Computing device (cpu/cuda:0) | --device |

**Outputs:**
| Name | Type | Description |
|------|------|-------------|
| embeddings | npz file | CLS, token, and attention embeddings |
| summary | stdout | Shape and dimension information |

**Example Usage:**
```bash
python examples/use_case_1_rna_embedding.py --input examples/data/test_seqs.txt --device cpu
```

**Example Data**: `examples/data/test_seqs.txt` - 2 RNA sequences for testing

**Key Features:**
- CLS token embeddings (sequence-level representations)
- Token-level embeddings (position-specific representations)
- Attention maps (structural relationship information)
- Supports sequences up to 1022 nucleotides
- Handles A, C, G, T/U nucleotides with automatic encoding

---

### UC-002: Secondary Structure Prediction
- **Description**: Predict RNA secondary structure using fine-tuned ERNIE-RNA models with multiple training datasets
- **Script Path**: `examples/use_case_2_secondary_structure.py`
- **Complexity**: medium
- **Priority**: high
- **Environment**: `./env_py39`
- **Source**: `repo/ERNIE-RNA/predict_ss_rna.py`, README.md#secondary-structure-prediction

**Inputs:**
| Name | Type | Description | Parameter |
|------|------|-------------|----------|
| input_file | file | FASTA file with RNA sequences | --input |
| dataset_name | choice | Training dataset (bpRNA-1m, RNAStralign, etc.) | --dataset |
| device | string | Computing device | --device |

**Outputs:**
| Name | Type | Description |
|------|------|-------------|
| ct_files | ct format | Fine-tuned and zero-shot structure predictions |
| analysis | stdout | Sequence information and file locations |

**Example Usage:**
```bash
python examples/use_case_2_secondary_structure.py --input examples/data/ss_prediction/bpRNA-1m_testseqs.fasta --dataset bpRNA-1m --device cpu
```

**Example Data**:
- `examples/data/ss_prediction/bpRNA-1m_testseqs.fasta` - Test sequences from bpRNA-1m
- `examples/data/ss_prediction/rna3db_testseqs.fasta` - RNA3DB test sequences
- `examples/data/ss_prediction/bpRNA-new_testseqs.fasta` - Novel RNA family tests

**Dataset Options:**
- `bpRNA-1m`: General RNA structure prediction
- `RNAStralign`: General RNA structure prediction
- `RIVAS`: RIVAS benchmark reproduction
- `RNA3DB`: RNA3DB-2D benchmark reproduction
- `bpRNA-new`: Novel RNA structure prediction
- `bpRNA-1m_RNAstralign`: Combined training dataset

---

### UC-003: 3D Closeness Prediction
- **Description**: Predict spatial relationships between RNA nucleotides in 3D space using attention mechanisms
- **Script Path**: `examples/use_case_3_3d_closeness.py`
- **Complexity**: medium
- **Priority**: medium
- **Environment**: `./env_py39`
- **Source**: `repo/ERNIE-RNA/predict_3d_clossness.py`, README.md#3d-closeness-prediction

**Inputs:**
| Name | Type | Description | Parameter |
|------|------|-------------|----------|
| input_file | file | Text or FASTA file with RNA sequences | --input |
| device | string | Computing device | --device |
| visualize | flag | Create visualization plots | --visualize |

**Outputs:**
| Name | Type | Description |
|------|------|-------------|
| closeness_maps | npy files | Numerical closeness matrices (0=far, 1=close) |
| visualizations | png files | Heatmap plots (if --visualize used) |

**Example Usage:**
```bash
python examples/use_case_3_3d_closeness.py --input examples/data/test_seqs.txt --device cpu --visualize
```

**Example Data**: `examples/data/test_seqs.txt` - RNA sequences for 3D analysis

**Applications:**
- RNA structure validation
- Spatial relationship analysis
- Structure-function studies

---

### UC-004: UTR MRL Prediction
- **Description**: Predict Mean Ribosome Loading (MRL) for 5' UTR sequences as translation efficiency measure
- **Script Path**: `examples/use_case_4_mrl_prediction.py`
- **Complexity**: medium
- **Priority**: high
- **Environment**: `./env_py39`
- **Source**: `repo/ERNIE-RNA/predict_MRL.py`, README.md#utr-mrl-prediction

**Inputs:**
| Name | Type | Description | Parameter |
|------|------|-------------|----------|
| input_file | file | FASTA file with 5' UTR sequences | --input |
| device | string | Computing device | --device |
| model_path | path | MRL prediction model checkpoint | --model_path |
| scaler_path | path | Normalization scaler file | --scaler_path |

**Outputs:**
| Name | Type | Description |
|------|------|-------------|
| mrl_scores | csv/txt | Normalized MRL prediction scores |
| analysis | stdout | Sequence analysis and results summary |

**Example Usage:**
```bash
python examples/use_case_4_mrl_prediction.py --input examples/data/MRL_data/seqs.fasta --device cpu
```

**Example Data**: `examples/data/MRL_data/seqs.fasta` - 5' UTR sequences for translation prediction

**Applications:**
- Translation efficiency analysis
- UTR functional characterization
- Gene expression prediction

---

## Summary

| Metric | Count |
|--------|-------|
| Total Found | 4 |
| Scripts Created | 4 |
| High Priority | 3 |
| Medium Priority | 1 |
| Low Priority | 0 |
| Demo Data Copied | ✅ |
| Filter Match | ✅ All use cases match RNA analysis criteria |

## Use Case Categories

**RNA Sequence Embedding (UC-001)**: Foundation representation learning
- Extracts sequence-level and token-level embeddings
- Provides attention maps for structural insights
- Essential for all downstream RNA analysis tasks

**Structure-aware RNA Representation (UC-002, UC-003)**:
- Secondary structure prediction with multiple training datasets
- 3D spatial closeness prediction using attention mechanisms
- Comprehensive structure analysis capabilities

**RNA Function Prediction (UC-004)**:
- Translation efficiency prediction for 5' UTR sequences
- Mean Ribosome Loading (MRL) scoring
- Functional characterization of regulatory regions

## Demo Data Index

| Source | Destination | Description | Use Cases |
|--------|-------------|-------------|-----------|
| `repo/ERNIE-RNA/data/test_seqs.txt` | `examples/data/test_seqs.txt` | 2 sample RNA sequences for general testing | UC-001, UC-003 |
| `repo/ERNIE-RNA/data/ss_prediction/bpRNA-1m_testseqs.fasta` | `examples/data/ss_prediction/bpRNA-1m_testseqs.fasta` | Test sequences from bpRNA-1m dataset | UC-002 |
| `repo/ERNIE-RNA/data/ss_prediction/rna3db_testseqs.fasta` | `examples/data/ss_prediction/rna3db_testseqs.fasta` | Test sequences from RNA3DB dataset | UC-002 |
| `repo/ERNIE-RNA/data/ss_prediction/bpRNA-new_testseqs.fasta` | `examples/data/ss_prediction/bpRNA-new_testseqs.fasta` | Test sequences for novel RNA families | UC-002 |
| `repo/ERNIE-RNA/data/MRL_data/seqs.fasta` | `examples/data/MRL_data/seqs.fasta` | 5' UTR sequences for MRL prediction | UC-004 |

## Technical Implementation Notes

### Model Dependencies
All use cases require downloading ERNIE-RNA pretrained models:
- Base model: `checkpoint/ERNIE-RNA_checkpoint/ERNIE-RNA_pretrain.pt`
- MRL model: `checkpoint/ERNIE-RNA_UTR_MRL_checkpoint/ERNIE-RNA-UTR_ML_CNN_checkpoint.pt`
- Normalization: `checkpoint/ERNIE-RNA_UTR_MRL_checkpoint/scaler.save`

### Environment Usage
- **Legacy Environment (`./env_py39`)**: All ERNIE-RNA use cases
- **Main Environment (`./env`)**: MCP server operations (future development)

### Input Format Flexibility
- UC-001, UC-003: Support both plain text and FASTA formats
- UC-002, UC-004: Require FASTA format (automatic conversion provided)
- All scripts handle format detection and conversion

### Error Handling
- Missing model file warnings with download instructions
- Input validation with helpful error messages
- Device compatibility checking (CPU/GPU)
- Output directory creation and management

### Performance Considerations
- CPU mode functional for all use cases
- GPU acceleration available with CUDA 11.3
- Memory requirements scale with sequence length
- Batch processing optimized for multiple sequences

## Validation Results
- ✅ All scripts are standalone and executable
- ✅ Relative paths work from project root
- ✅ Demo data copied and accessible
- ✅ Error handling and help text included
- ✅ Environment compatibility verified
- ✅ Use case coverage matches filter criteria (RNA analysis tasks)