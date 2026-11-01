"""MCP Server for ERNIE-RNA

Provides both synchronous and asynchronous (submit) APIs for RNA analysis tools.
"""

from fastmcp import FastMCP
from pathlib import Path
from typing import Optional, List, Union
import sys
import json
import tempfile
import os
import inspect
import contextlib

# Setup paths
SCRIPT_DIR = Path(__file__).parent.resolve()
MCP_ROOT = SCRIPT_DIR.parent
SCRIPTS_DIR = MCP_ROOT / "scripts"
CONFIGS_DIR = MCP_ROOT / "configs"
EXAMPLES_DIR = MCP_ROOT / "examples"

# Add scripts to path
sys.path.insert(0, str(SCRIPTS_DIR))

from src.jobs.manager import job_manager
from loguru import logger
from lib.config import load_config

# Create MCP server
mcp = FastMCP("ERNIE-RNA")


def _load_config(config_file=None):
    """Load an explicit config or return an empty config when none is supplied."""
    return load_config(config_file)


def _merge_script_config(config=None, **overrides):
    """Return script config with explicit non-None call options taking precedence."""
    merged = {**(config or {})}
    merged.update({key: value for key, value in overrides.items() if value is not None})
    return merged


def _embedding_response(result):
    """Replace large ndarray values with metadata safe for the MCP transport."""
    response = dict(result)
    script_result = response.get("result")
    if not isinstance(script_result, dict):
        return response

    compact_result = dict(script_result)
    artifacts = {}
    for key, value in script_result.items():
        if hasattr(value, "shape") and hasattr(value, "dtype"):
            artifacts[key] = {
                "shape": [int(dimension) for dimension in value.shape],
                "dtype": str(value.dtype),
                "format": "npz",
                "path": response.get("output_file"),
            }
            compact_result.pop(key)

    compact_result["artifacts"] = artifacts
    response["result"] = compact_result
    return response


def _call_sync_tool(fn, *, input_file, output_file=None, output_dir=None,
                    config_file=None, mock_mode=None, **kwargs):
    """Invoke a script function with its real API, not the MCP-facing names."""
    config = _load_config(config_file)
    call_kwargs = {}
    parameters = inspect.signature(fn).parameters

    if "input_file" in parameters:
        call_kwargs["input_file"] = input_file
    elif "input" in parameters:
        call_kwargs["input"] = input_file

    if output_file is not None and "output_file" in parameters:
        call_kwargs["output_file"] = output_file
    if output_dir is not None and "output_dir" in parameters:
        call_kwargs["output_dir"] = output_dir
    if output_file is not None and output_dir is None and "output_dir" in parameters:
        call_kwargs["output_dir"] = str(Path(output_file).parent)

    if "config" in parameters:
        call_kwargs["config"] = config
    if mock_mode is not None:
        config = _merge_script_config(config, use_mock_mode=mock_mode)
        if "config" in parameters:
            call_kwargs["config"] = config
        if "use_mock_mode" in parameters:
            call_kwargs["use_mock_mode"] = mock_mode

    accepts_kwargs = any(
        parameter.kind == inspect.Parameter.VAR_KEYWORD
        for parameter in parameters.values()
    )
    if output_file is not None and accepts_kwargs:
        call_kwargs["output_file"] = output_file
    for key, value in kwargs.items():
        if value is not None and (key in parameters or accepts_kwargs):
            call_kwargs[key] = value
    with contextlib.redirect_stdout(sys.stderr):
        return fn(**call_kwargs)

# ==============================================================================
# Job Management Tools (for async operations)
# ==============================================================================

@mcp.tool()
def get_job_status(job_id: str) -> dict:
    """
    Get the status of a submitted job.

    Args:
        job_id: The job ID returned from a submit_* function

    Returns:
        Dictionary with job status, timestamps, progress, and any errors
    """
    return job_manager.get_job_status(job_id)

@mcp.tool()
def get_job_result(job_id: str) -> dict:
    """
    Get the results of a completed job.

    Args:
        job_id: The job ID of a completed job

    Returns:
        Dictionary with the job results or error if not completed.
        For batch jobs, includes summary of all processed files.
    """
    return job_manager.get_job_result(job_id)

@mcp.tool()
def get_job_log(job_id: str, tail: int = 50) -> dict:
    """
    Get log output from a running or completed job.

    Args:
        job_id: The job ID to get logs for
        tail: Number of lines from end (default: 50, use 0 for all)

    Returns:
        Dictionary with log lines and total line count
    """
    return job_manager.get_job_log(job_id, tail)

@mcp.tool()
def cancel_job(job_id: str) -> dict:
    """
    Cancel a running job.

    Args:
        job_id: The job ID to cancel

    Returns:
        Success or error message
    """
    return job_manager.cancel_job(job_id)

@mcp.tool()
def list_jobs(status: Optional[str] = None, limit: int = 20) -> dict:
    """
    List submitted jobs.

    Args:
        status: Filter by status (pending, running, completed, failed, cancelled)
        limit: Maximum number of jobs to return (default: 20)

    Returns:
        List of jobs with their status and progress
    """
    return job_manager.list_jobs(status, limit)

@mcp.tool()
def cleanup_old_jobs(days: int = 7) -> dict:
    """
    Clean up completed jobs older than specified days.

    Args:
        days: Number of days (default: 7)

    Returns:
        Number of jobs cleaned up
    """
    return job_manager.cleanup_old_jobs(days)

# ==============================================================================
# Synchronous Tools - RNA Embedding Extraction
# ==============================================================================

@mcp.tool()
def extract_rna_embeddings(
    input_file: str,
    output_file: Optional[str] = None,
    config_file: Optional[str] = None,
    embedding_type: str = "cls",
    mock_mode: bool = True
) -> dict:
    """
    Extract RNA sequence embeddings using ERNIE-RNA model.

    This is a fast operation (~5 seconds) that extracts embeddings from RNA sequences.
    Supports CLS token embeddings, sequence-level embeddings, or attention weights.

    Args:
        input_file: Path to input file containing RNA sequences (plain text, one per line)
        output_file: Optional path to save embeddings (.npz file)
        config_file: Optional configuration file (uses default if not specified)
        embedding_type: Type of embeddings: 'cls', 'sequence', or 'attention' (default: 'cls')
        mock_mode: Use mock mode for testing without models (default: True)

    Returns:
        Dictionary with embedding results and output file path
    """
    from rna_embedding_extraction import run_rna_embedding_extraction

    try:
        config_file = config_file or str(CONFIGS_DIR / "rna_embedding_config.json")
        if not output_file:
            output_file = str(Path(input_file).with_suffix('.npz'))

        result = _call_sync_tool(
            run_rna_embedding_extraction,
            input_file=input_file,
            output_file=output_file,
            config_file=config_file,
            embedding_type=embedding_type,
            mock_mode=mock_mode,
        )

        return {"status": "success", **_embedding_response(result)}

    except FileNotFoundError as e:
        return {"status": "error", "error": f"File not found: {e}"}
    except ValueError as e:
        return {"status": "error", "error": f"Invalid input: {e}"}
    except Exception as e:
        logger.error(f"RNA embedding extraction failed: {e}")
        return {"status": "error", "error": str(e)}

# ==============================================================================
# Synchronous Tools - MRL Prediction
# ==============================================================================

@mcp.tool()
def predict_mrl(
    input_file: str,
    output_file: Optional[str] = None,
    config_file: Optional[str] = None,
    mock_mode: bool = True
) -> dict:
    """
    Predict Mean Ribosome Loading (MRL) for 5' UTR sequences.

    This is a fast operation (~5 seconds) that predicts translation efficiency
    from 5' UTR sequences using ERNIE-RNA model.

    Args:
        input_file: Path to FASTA file containing 5' UTR sequences
        output_file: Optional path to save predictions (.csv file)
        config_file: Optional configuration file (uses default if not specified)
        mock_mode: Use mock mode for testing without models (default: True)

    Returns:
        Dictionary with MRL prediction results and output file path
    """
    from mrl_prediction import run_mrl_prediction

    try:
        config_file = config_file or str(CONFIGS_DIR / "mrl_prediction_config.json")
        # Set default output. The script takes its output directory.
        if not output_file:
            base_name = Path(input_file).stem
            output_file = str(Path(input_file).parent / f"{base_name}_mrl.csv")

        result = _call_sync_tool(
            run_mrl_prediction,
            input_file=input_file,
            output_file=output_file,
            config_file=config_file,
            mock_mode=mock_mode,
        )

        return {"status": "success", **result}

    except FileNotFoundError as e:
        return {"status": "error", "error": f"File not found: {e}"}
    except ValueError as e:
        return {"status": "error", "error": f"Invalid input: {e}"}
    except Exception as e:
        logger.error(f"MRL prediction failed: {e}")
        return {"status": "error", "error": str(e)}

# ==============================================================================
# Synchronous Tools - 3D Closeness Prediction
# ==============================================================================

@mcp.tool()
def predict_3d_closeness(
    input_file: str,
    output_file: Optional[str] = None,
    config_file: Optional[str] = None,
    visualization: bool = False,
    mock_mode: bool = True
) -> dict:
    """
    Predict 3D closeness/distance maps for RNA sequences.

    This operation (~8 seconds) generates contact maps showing spatial proximity
    between nucleotides in RNA 3D structures.

    Args:
        input_file: Path to file containing RNA sequences (.txt or .fasta)
        output_file: Optional path to save distance maps (.npy file)
        config_file: Optional configuration file (uses default if not specified)
        visualization: Generate visualization plots (default: False)
        mock_mode: Use mock mode for testing without models (default: True)

    Returns:
        Dictionary with 3D closeness results and output file paths
    """
    from closeness_3d_prediction import run_closeness_3d_prediction

    try:
        config_file = config_file or str(CONFIGS_DIR / "closeness_3d_config.json")
        if not output_file:
            base_name = Path(input_file).stem
            output_file = str(Path(input_file).parent / f"{base_name}_3d_closeness.npy")

        result = _call_sync_tool(
            run_closeness_3d_prediction,
            input_file=input_file,
            output_file=output_file,
            config_file=config_file,
            visualize=visualization,
            mock_mode=mock_mode,
        )

        return {"status": "success", **result}

    except FileNotFoundError as e:
        return {"status": "error", "error": f"File not found: {e}"}
    except ValueError as e:
        return {"status": "error", "error": f"Invalid input: {e}"}
    except Exception as e:
        logger.error(f"3D closeness prediction failed: {e}")
        return {"status": "error", "error": str(e)}

# ==============================================================================
# Both Sync and Submit - Secondary Structure Prediction
# ==============================================================================

@mcp.tool()
def predict_secondary_structure(
    input_file: str,
    output_dir: Optional[str] = None,
    config_file: Optional[str] = None,
    dataset: str = "bpRNA-1m",
    mock_mode: bool = True
) -> dict:
    """
    Predict RNA secondary structure (synchronous version).

    This operation (~10 seconds) predicts RNA secondary structure using
    trained models on various datasets.

    Args:
        input_file: Path to FASTA file containing RNA sequences
        output_dir: Optional directory to save .ct files (uses input file directory if not specified)
        config_file: Optional configuration file (uses default if not specified)
        dataset: Training dataset for model: 'bpRNA-1m', 'RNA3DB', 'RNAStralign', 'RIVAS', 'bpRNA-new', or 'bpRNA-1m_RNAstralign' (default: 'bpRNA-1m')
        mock_mode: Use mock mode for testing without models (default: True)

    Returns:
        Dictionary with secondary structure prediction results
    """
    from secondary_structure_prediction import run_secondary_structure_prediction

    try:
        config_file = config_file or str(CONFIGS_DIR / "secondary_structure_config.json")
        if not output_dir:
            output_dir = str(Path(input_file).parent)

        result = _call_sync_tool(
            run_secondary_structure_prediction,
            input_file=input_file,
            output_dir=output_dir,
            config_file=config_file,
            dataset_name=dataset,
            mock_mode=mock_mode,
        )

        return {"status": "success", **result}

    except FileNotFoundError as e:
        return {"status": "error", "error": f"File not found: {e}"}
    except ValueError as e:
        return {"status": "error", "error": f"Invalid input: {e}"}
    except Exception as e:
        logger.error(f"Secondary structure prediction failed: {e}")
        return {"status": "error", "error": str(e)}

@mcp.tool()
def submit_secondary_structure_prediction(
    input_file: str,
    output_dir: Optional[str] = None,
    config_file: Optional[str] = None,
    dataset: str = "bpRNA-1m",
    job_name: Optional[str] = None,
    mock_mode: bool = False
) -> dict:
    """
    Submit secondary structure prediction for background processing.

    Use this for large files or when using real models (not mock mode).
    This version runs without mock mode by default for full model predictions.

    Args:
        input_file: Path to FASTA file containing RNA sequences
        output_dir: Optional directory to save .ct files
        config_file: Optional configuration file
        dataset: Training dataset for model (default: 'bpRNA-1m')
        job_name: Optional name for the job
        mock_mode: Use mock mode (default: False for real predictions)

    Returns:
        Dictionary with job_id for tracking. Use:
        - get_job_status(job_id) to check progress
        - get_job_result(job_id) to get results when completed
    """
    script_path = str(SCRIPTS_DIR / "secondary_structure_prediction.py")

    # Set default output directory
    if not output_dir:
        output_dir = str(Path(input_file).parent / f"ss_output_{Path(input_file).stem}")

    args = {
        "input": input_file,
        "output": output_dir,
        "dataset": dataset,
    }

    if config_file:
        args["config"] = config_file
    args["mock_mode"] = mock_mode

    job_name = job_name or f"ss_prediction_{Path(input_file).stem}"

    return job_manager.submit_job(
        script_path=script_path,
        args=args,
        job_name=job_name
    )

# ==============================================================================
# Batch Processing Tools
# ==============================================================================

@mcp.tool()
def submit_batch_rna_embeddings(
    input_files: List[str],
    output_dir: Optional[str] = None,
    config_file: Optional[str] = None,
    embedding_type: str = "cls",
    job_name: Optional[str] = None,
    mock_mode: bool = True
) -> dict:
    """
    Submit batch RNA embedding extraction for multiple input files.

    Processes multiple RNA sequence files in a single job.

    Args:
        input_files: List of input file paths containing RNA sequences
        output_dir: Directory to save all embedding outputs
        config_file: Optional configuration file
        embedding_type: Type of embeddings: 'cls', 'sequence', or 'attention'
        job_name: Optional name for the batch job
        mock_mode: Use mock mode for testing

    Returns:
        Dictionary with job_id for tracking the batch job
    """
    script_path = str(SCRIPTS_DIR / "rna_embedding_extraction.py")
    if not input_files:
        return {"status": "error", "error": "input_files must not be empty"}

    args = {"embedding_type": embedding_type}
    if output_dir:
        args["output_dir"] = output_dir

    if config_file:
        args["config"] = config_file
    args["mock_mode"] = mock_mode

    job_name = job_name or f"batch_embeddings_{len(input_files)}_files"

    return job_manager.submit_job(
        script_path=script_path,
        args=args,
        job_name=job_name,
        batch_inputs=input_files
    )

@mcp.tool()
def submit_batch_mrl_prediction(
    input_files: List[str],
    output_dir: Optional[str] = None,
    config_file: Optional[str] = None,
    job_name: Optional[str] = None,
    mock_mode: bool = True
) -> dict:
    """
    Submit batch MRL prediction for multiple 5' UTR sequence files.

    Processes multiple FASTA files in a single job.

    Args:
        input_files: List of FASTA file paths containing 5' UTR sequences
        output_dir: Directory to save all MRL prediction outputs
        config_file: Optional configuration file
        job_name: Optional name for the batch job
        mock_mode: Use mock mode for testing

    Returns:
        Dictionary with job_id for tracking the batch job
    """
    script_path = str(SCRIPTS_DIR / "mrl_prediction.py")
    if not input_files:
        return {"status": "error", "error": "input_files must not be empty"}

    args = {}
    if output_dir:
        args["output_dir"] = output_dir

    if config_file:
        args["config"] = config_file
    args["mock_mode"] = mock_mode

    job_name = job_name or f"batch_mrl_{len(input_files)}_files"

    return job_manager.submit_job(
        script_path=script_path,
        args=args,
        job_name=job_name,
        batch_inputs=input_files
    )

@mcp.tool()
def submit_batch_3d_closeness(
    input_files: List[str],
    output_dir: Optional[str] = None,
    config_file: Optional[str] = None,
    visualization: bool = False,
    job_name: Optional[str] = None,
    mock_mode: bool = True
) -> dict:
    """
    Submit batch 3D closeness prediction for multiple sequence files.

    Processes multiple sequence files in a single job.

    Args:
        input_files: List of sequence file paths (.txt or .fasta)
        output_dir: Directory to save all 3D closeness outputs
        config_file: Optional configuration file
        visualization: Generate visualization plots for all sequences
        job_name: Optional name for the batch job
        mock_mode: Use mock mode for testing

    Returns:
        Dictionary with job_id for tracking the batch job
    """
    script_path = str(SCRIPTS_DIR / "closeness_3d_prediction.py")
    if not input_files:
        return {"status": "error", "error": "input_files must not be empty"}

    args = {}
    if output_dir:
        args["output_dir"] = output_dir

    if config_file:
        args["config"] = config_file
    if visualization:
        args["visualize"] = True
    args["mock_mode"] = mock_mode

    job_name = job_name or f"batch_3d_closeness_{len(input_files)}_files"

    return job_manager.submit_job(
        script_path=script_path,
        args=args,
        job_name=job_name,
        batch_inputs=input_files
    )

@mcp.tool()
def submit_batch_secondary_structure(
    input_files: List[str],
    output_dir: Optional[str] = None,
    config_file: Optional[str] = None,
    dataset: str = "bpRNA-1m",
    job_name: Optional[str] = None,
    mock_mode: bool = False
) -> dict:
    """
    Submit batch secondary structure prediction for multiple FASTA files.

    Processes multiple FASTA files in a single job.

    Args:
        input_files: List of FASTA file paths containing RNA sequences
        output_dir: Directory to save all .ct files
        config_file: Optional configuration file
        dataset: Training dataset for model
        job_name: Optional name for the batch job
        mock_mode: Use mock mode for testing (default: False for real predictions)

    Returns:
        Dictionary with job_id for tracking the batch job
    """
    script_path = str(SCRIPTS_DIR / "secondary_structure_prediction.py")
    if not input_files:
        return {"status": "error", "error": "input_files must not be empty"}

    args = {
        "dataset": dataset,
    }
    if output_dir:
        args["output"] = output_dir

    if config_file:
        args["config"] = config_file
    args["mock_mode"] = mock_mode

    job_name = job_name or f"batch_ss_prediction_{len(input_files)}_files"

    return job_manager.submit_job(
        script_path=script_path,
        args=args,
        job_name=job_name,
        batch_inputs=input_files
    )

# ==============================================================================
# Utility Tools
# ==============================================================================

@mcp.tool()
def list_example_files() -> dict:
    """
    List available example data files for testing.

    Returns:
        Dictionary with available example files and their descriptions
    """
    try:
        examples_data = EXAMPLES_DIR / "data"
        if not examples_data.exists():
            return {"status": "error", "error": "Examples directory not found"}

        files = []

        # Find all data files
        for file_path in examples_data.rglob("*"):
            if file_path.is_file():
                rel_path = file_path.relative_to(examples_data)
                files.append({
                    "path": str(file_path),
                    "name": str(rel_path),
                    "size_bytes": file_path.stat().st_size,
                    "type": "FASTA" if file_path.suffix.lower() in ['.fasta', '.fa'] else
                           "Text" if file_path.suffix.lower() in ['.txt'] else
                           "Other"
                })

        # Sort by name
        files.sort(key=lambda x: x["name"])

        return {
            "status": "success",
            "examples_directory": str(examples_data),
            "files": files,
            "total_files": len(files)
        }

    except Exception as e:
        logger.error(f"Failed to list example files: {e}")
        return {"status": "error", "error": str(e)}

@mcp.tool()
def get_tool_info() -> dict:
    """
    Get information about all available ERNIE-RNA tools.

    Returns:
        Dictionary with tool descriptions, capabilities, and usage examples
    """
    return {
        "status": "success",
        "server_info": {
            "name": "ERNIE-RNA",
            "version": "1.0.0",
            "description": "MCP server for RNA analysis using ERNIE-RNA models"
        },
        "tool_categories": {
            "job_management": {
                "description": "Tools for managing long-running jobs",
                "tools": [
                    "get_job_status", "get_job_result", "get_job_log",
                    "cancel_job", "list_jobs", "cleanup_old_jobs"
                ]
            },
            "sync_analysis": {
                "description": "Fast RNA analysis tools (results in seconds)",
                "tools": [
                    "extract_rna_embeddings", "predict_mrl", "predict_3d_closeness",
                    "predict_secondary_structure"
                ]
            },
            "submit_analysis": {
                "description": "Submit long-running RNA analysis jobs",
                "tools": [
                    "submit_secondary_structure_prediction"
                ]
            },
            "batch_processing": {
                "description": "Process multiple files in batch jobs",
                "tools": [
                    "submit_batch_rna_embeddings", "submit_batch_mrl_prediction",
                    "submit_batch_3d_closeness", "submit_batch_secondary_structure"
                ]
            },
            "utilities": {
                "description": "Helper and information tools",
                "tools": [
                    "list_example_files", "get_tool_info"
                ]
            }
        },
        "workflow_examples": {
            "quick_analysis": "Use extract_rna_embeddings with input_file for immediate results",
            "long_running": "Use submit_* functions, then get_job_status and get_job_result",
            "batch_processing": "Use submit_batch_* functions for multiple files"
        }
    }

# ==============================================================================
# Entry Point
# ==============================================================================

if __name__ == "__main__":
    mcp.run()
