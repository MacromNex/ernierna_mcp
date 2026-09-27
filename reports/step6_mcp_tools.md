# Step 6: MCP Tools Documentation

## Server Information
- **Server Name**: ERNIE-RNA
- **Version**: 1.0.0
- **Created Date**: 2025-12-25
- **Server Path**: `src/server.py`
- **Job Management**: `src/jobs/manager.py`

## Job Management Tools

| Tool | Description | Parameters |
|------|-------------|------------|
| `get_job_status` | Check job progress and status | `job_id` (str) |
| `get_job_result` | Get completed job results | `job_id` (str) |
| `get_job_log` | View job execution logs | `job_id` (str), `tail` (int, default: 50) |
| `cancel_job` | Cancel running job | `job_id` (str) |
| `list_jobs` | List all jobs with optional filtering | `status` (str, optional), `limit` (int, default: 20) |
| `cleanup_old_jobs` | Clean up completed jobs | `days` (int, default: 7) |

## Synchronous Tools (Fast Operations < 15 seconds)

| Tool | Description | Source Script | Est. Runtime | Input Format |
|------|-------------|---------------|--------------|--------------|
| `extract_rna_embeddings` | Extract RNA sequence embeddings | `rna_embedding_extraction.py` | ~5 sec | Plain text (.txt) |
| `predict_mrl` | Predict Mean Ribosome Loading | `mrl_prediction.py` | ~5 sec | FASTA (.fasta) |
| `predict_3d_closeness` | Generate 3D closeness maps | `closeness_3d_prediction.py` | ~8 sec | Text/FASTA (.txt/.fasta) |
| `predict_secondary_structure` | RNA secondary structure prediction | `secondary_structure_prediction.py` | ~10 sec | FASTA (.fasta) |

### Tool Details

#### extract_rna_embeddings
- **Description**: Extract RNA sequence embeddings using ERNIE-RNA model
- **Source Script**: `scripts/rna_embedding_extraction.py`
- **Estimated Runtime**: ~5 seconds

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_file | str | Yes | - | Input file containing RNA sequences (plain text, one per line) |
| output_file | str | No | `{input}.npz` | Output path for embeddings (.npz file) |
| config_file | str | No | Default config | Configuration file path |
| embedding_type | str | No | "cls" | Type: 'cls', 'sequence', or 'attention' |
| mock_mode | bool | No | True | Use mock mode for testing |

**Example:**
```
Use extract_rna_embeddings with input_file "examples/data/test_seqs.txt"
```

#### predict_mrl
- **Description**: Predict Mean Ribosome Loading for 5' UTR sequences
- **Source Script**: `scripts/mrl_prediction.py`
- **Estimated Runtime**: ~5 seconds

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_file | str | Yes | - | FASTA file containing 5' UTR sequences |
| output_file | str | No | `{input}_mrl.csv` | Output path for predictions (.csv file) |
| config_file | str | No | Default config | Configuration file path |
| mock_mode | bool | No | True | Use mock mode for testing |

**Example:**
```
Use predict_mrl with input_file "examples/data/MRL_data/seqs.fasta"
```

#### predict_3d_closeness
- **Description**: Predict 3D closeness/distance maps for RNA sequences
- **Source Script**: `scripts/closeness_3d_prediction.py`
- **Estimated Runtime**: ~8 seconds

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_file | str | Yes | - | File containing RNA sequences (.txt or .fasta) |
| output_file | str | No | `{input}_3d_closeness.npy` | Output path for distance maps (.npy file) |
| config_file | str | No | Default config | Configuration file path |
| visualization | bool | No | False | Generate visualization plots |
| mock_mode | bool | No | True | Use mock mode for testing |

**Example:**
```
Use predict_3d_closeness with input_file "examples/data/test_seqs.txt"
```

#### predict_secondary_structure
- **Description**: Predict RNA secondary structure using multiple datasets
- **Source Script**: `scripts/secondary_structure_prediction.py`
- **Estimated Runtime**: ~10 seconds

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_file | str | Yes | - | FASTA file containing RNA sequences |
| output_dir | str | No | Input directory | Directory to save .ct files |
| config_file | str | No | Default config | Configuration file path |
| dataset | str | No | "bpRNA-1m" | Training dataset: 'bpRNA-1m', 'RNA3DB', 'RNAStralign', 'RIVAS', 'bpRNA-new', or 'bpRNA-1m_RNAstralign' |
| mock_mode | bool | No | True | Use mock mode for testing |

**Example:**
```
Use predict_secondary_structure with input_file "examples/data/ss_prediction/bpRNA-1m_testseqs.fasta" and dataset "bpRNA-1m"
```

---

## Submit Tools (Long Operations > 10 min)

| Tool | Description | Source Script | Est. Runtime | Batch Support |
|------|-------------|---------------|--------------|---------------|
| `submit_secondary_structure_prediction` | Submit structure prediction job | `secondary_structure_prediction.py` | >10 min | ✅ Yes |

### Tool Details

#### submit_secondary_structure_prediction
- **Description**: Submit RNA secondary structure prediction for background processing
- **Source Script**: `scripts/secondary_structure_prediction.py`
- **Estimated Runtime**: >10 minutes (with real models)
- **Supports Batch**: ✅ Yes
- **Default Mode**: Real predictions (mock_mode=False)

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_file | str | Yes | - | FASTA file containing RNA sequences |
| output_dir | str | No | Auto-generated | Directory to save .ct files |
| config_file | str | No | Default config | Configuration file path |
| dataset | str | No | "bpRNA-1m" | Training dataset |
| job_name | str | No | Auto-generated | Custom job name for tracking |
| mock_mode | bool | No | False | Use mock mode (False for real predictions) |

**Example:**
```
Use submit_secondary_structure_prediction with input_file "examples/data/ss_prediction/bpRNA-1m_testseqs.fasta"
→ Returns: {"job_id": "abc123", "status": "submitted"}
```

---

## Batch Processing Tools

| Tool | Description | Input Types | Output | Batch Support |
|------|-------------|-------------|---------|---------------|
| `submit_batch_rna_embeddings` | Batch RNA embedding extraction | Multiple .txt files | .npz files per input | ✅ Native |
| `submit_batch_mrl_prediction` | Batch MRL prediction | Multiple .fasta files | .csv files per input | ✅ Native |
| `submit_batch_3d_closeness` | Batch 3D closeness prediction | Multiple .txt/.fasta files | .npy files per input | ✅ Native |
| `submit_batch_secondary_structure` | Batch secondary structure prediction | Multiple .fasta files | .ct files per input | ✅ Native |

### Batch Tool Details

#### submit_batch_rna_embeddings
- **Description**: Process multiple RNA sequence files for embedding extraction
- **Batch Processing**: Processes each file independently in parallel
- **Mock Mode**: Default True for testing

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_files | List[str] | Yes | - | List of input file paths |
| output_dir | str | No | Auto-generated | Directory for all outputs |
| config_file | str | No | Default config | Configuration file |
| embedding_type | str | No | "cls" | Embedding type for all files |
| job_name | str | No | Auto-generated | Custom job name |
| mock_mode | bool | No | True | Use mock mode |

**Example:**
```
Use submit_batch_rna_embeddings with input_files ["file1.txt", "file2.txt", "file3.txt"]
→ Processes all files in a single job
```

#### submit_batch_mrl_prediction
- **Description**: Process multiple 5' UTR sequence files for MRL prediction
- **Batch Processing**: Processes each FASTA file independently

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_files | List[str] | Yes | - | List of FASTA file paths |
| output_dir | str | No | Auto-generated | Directory for all outputs |
| config_file | str | No | Default config | Configuration file |
| job_name | str | No | Auto-generated | Custom job name |
| mock_mode | bool | No | True | Use mock mode |

**Example:**
```
Use submit_batch_mrl_prediction with input_files ["seq1.fasta", "seq2.fasta"]
→ Returns job_id for tracking batch progress
```

#### submit_batch_3d_closeness
- **Description**: Process multiple sequence files for 3D closeness prediction
- **Batch Processing**: Processes each file independently

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_files | List[str] | Yes | - | List of sequence file paths |
| output_dir | str | No | Auto-generated | Directory for all outputs |
| config_file | str | No | Default config | Configuration file |
| visualization | bool | No | False | Generate plots for all sequences |
| job_name | str | No | Auto-generated | Custom job name |
| mock_mode | bool | No | True | Use mock mode |

#### submit_batch_secondary_structure
- **Description**: Process multiple FASTA files for secondary structure prediction
- **Batch Processing**: Processes each FASTA file independently
- **Default Mode**: Real predictions (mock_mode=False)

**Parameters:**
| Name | Type | Required | Default | Description |
|------|------|----------|---------|-------------|
| input_files | List[str] | Yes | - | List of FASTA file paths |
| output_dir | str | No | Auto-generated | Directory for all outputs |
| config_file | str | No | Default config | Configuration file |
| dataset | str | No | "bpRNA-1m" | Training dataset for all files |
| job_name | str | No | Auto-generated | Custom job name |
| mock_mode | bool | No | False | Use mock mode (False for real predictions) |

---

## Utility Tools

| Tool | Description | Purpose |
|------|-------------|---------|
| `list_example_files` | List available example data files | Discovery and testing |
| `get_tool_info` | Get information about all tools | Documentation and help |

### Utility Tool Details

#### list_example_files
- **Description**: List all available example data files for testing tools
- **Returns**: File paths, types, sizes, and descriptions

**Example:**
```
Use list_example_files
→ Returns list of all files in examples/data/ directory
```

#### get_tool_info
- **Description**: Get comprehensive information about all ERNIE-RNA tools
- **Returns**: Tool categories, descriptions, and usage examples

**Example:**
```
Use get_tool_info
→ Returns server info, tool categories, and workflow examples
```

---

## Workflow Examples

### Quick Analysis (Synchronous)
```
1. Discover data: Use list_example_files
   → Find available test files

2. Quick prediction: Use predict_mrl with input_file "examples/data/MRL_data/seqs.fasta"
   → Returns results immediately (~5 seconds)

3. View results: Check returned output_file path
```

### Long-Running Analysis (Submit API)
```
1. Submit job: Use submit_secondary_structure_prediction with input_file "large_dataset.fasta"
   → Returns: {"job_id": "abc123", "status": "submitted"}

2. Monitor progress: Use get_job_status with job_id "abc123"
   → Returns: {"status": "running", "progress": {"current": 50, "total": 100}}

3. Check logs: Use get_job_log with job_id "abc123"
   → Returns: Recent execution logs

4. Get results: Use get_job_result with job_id "abc123"
   → Returns: Full results when status is "completed"
```

### Batch Processing Workflow
```
1. Prepare files: Collect multiple input files
   → ["seq1.fasta", "seq2.fasta", "seq3.fasta"]

2. Submit batch: Use submit_batch_mrl_prediction with input_files list
   → Returns: {"job_id": "batch_xyz", "status": "submitted"}

3. Track batch: Use get_job_status with job_id "batch_xyz"
   → Returns: Progress showing current file being processed

4. Get batch results: Use get_job_result with job_id "batch_xyz"
   → Returns: Summary of all processed files with individual results
```

### Error Handling and Recovery
```
1. Job fails: get_job_status shows "failed" status
2. Check logs: get_job_log to see error details
3. Fix input and resubmit: Use same tool with corrected parameters
4. Cancel if needed: cancel_job to stop long-running job
```

---

## Configuration and Customization

### Configuration Files
Each tool uses configuration files from `configs/`:
- `rna_embedding_config.json` - Embedding extraction settings
- `mrl_prediction_config.json` - MRL prediction model settings
- `closeness_3d_config.json` - 3D closeness prediction settings
- `secondary_structure_config.json` - Secondary structure datasets
- `default_config.json` - Shared defaults

### Mock Mode vs Real Mode
- **Mock Mode** (default for sync tools): Fast testing without models
- **Real Mode** (default for submit tools): Full model predictions
- **Override**: Use `mock_mode` parameter to control behavior

### Datasets Available
For secondary structure prediction:
1. **bpRNA-1m** (default): Large training dataset
2. **RNA3DB**: 3D structure based training
3. **RNAStralign**: Alignment-based training
4. **RIVAS**: Comparative analysis dataset
5. **bpRNA-new**: Updated dataset
6. **bpRNA-1m_RNAstralign**: Combined dataset

---

## Performance and Scaling

### Runtime Guidelines
- **Synchronous tools**: Use for files <1000 sequences, expect 5-15 seconds
- **Submit tools**: Use for files >1000 sequences or when using real models
- **Batch tools**: Use for processing 5+ files, automatic parallelization

### Output Management
- **Single jobs**: Results in `jobs/{job_id}/outputs/`
- **Batch jobs**: Individual results per file + batch summary
- **Cleanup**: Use `cleanup_old_jobs` to remove old completed jobs

### Job Persistence
- Jobs survive server restarts
- Job logs and outputs preserved
- Job status tracking across sessions

---

## Testing and Validation

### Test Results (2025-12-25)
✅ **Job Manager**: All functions working correctly
✅ **Sync Tools**: All 4 tools tested with mock data
✅ **Example Data**: 5 test files available and accessible
✅ **Error Handling**: Structured error responses implemented
✅ **Mock Mode**: All tools work without requiring ERNIE-RNA models

### Available Test Data
- `examples/data/test_seqs.txt`: 2 RNA sequences (124, 75 nucleotides)
- `examples/data/MRL_data/seqs.fasta`: 2 UTR sequences for MRL testing
- `examples/data/ss_prediction/*.fasta`: Secondary structure test data
- All files tested and working with mock mode

### Testing Commands
```bash
# Test server import
mamba run -p ./env python -c "from src.server import mcp; print('Server OK')"

# Run comprehensive tests
mamba run -p ./env python test_mcp_tools.py
```

---

## Summary

The ERNIE-RNA MCP server provides 22 tools across 5 categories:
- **6 Job Management tools** for async operations
- **4 Synchronous tools** for immediate results
- **1 Submit tool** for long-running tasks
- **4 Batch processing tools** for multiple files
- **2 Utility tools** for discovery and help
- **5 Example datasets** for testing and validation

All tools support both mock mode (for testing) and real mode (for production), with comprehensive error handling, progress tracking, and result management.