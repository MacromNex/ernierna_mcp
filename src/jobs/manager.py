"""Job management for long-running tasks."""

import uuid
import json
import subprocess
import threading
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
import os
import signal
import re
import sys


_JOB_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_TERMINAL_STATUSES = {"completed", "failed", "cancelled"}

class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class JobManager:
    """Manages asynchronous job execution."""

    def __init__(self, jobs_dir: Path = None):
        self.jobs_dir = jobs_dir or Path(
            os.environ.get("ERNIERNA_JOBS_DIR")
            or Path(__file__).parent.parent.parent / "jobs"
        )
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self.jobs_dir = self.jobs_dir.resolve()
        self._running_jobs: Dict[str, subprocess.Popen] = {}
        self._job_threads: Dict[str, threading.Thread] = {}
        self._cancel_events: Dict[str, threading.Event] = {}
        self._state_lock = threading.RLock()

    def submit_job(
        self,
        script_path: str,
        args: Dict[str, Any],
        job_name: str = None,
        batch_inputs: List[str] = None
    ) -> Dict[str, Any]:
        """Submit a new job for background execution.

        Args:
            script_path: Path to the script to run
            args: Arguments to pass to the script
            job_name: Optional name for the job
            batch_inputs: List of input files for batch processing

        Returns:
            Dict with job_id and status
        """
        job_id = str(uuid.uuid4())[:8]
        job_dir = self.jobs_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)

        # Create output directory for this job
        output_dir = job_dir / "outputs"
        output_dir.mkdir(parents=True, exist_ok=True)

        # Save job metadata
        metadata = {
            "job_id": job_id,
            "job_name": job_name or f"job_{job_id}",
            "script": script_path,
            "args": args,
            "batch_inputs": batch_inputs,
            "status": JobStatus.PENDING.value,
            "submitted_at": datetime.now().isoformat(),
            "started_at": None,
            "completed_at": None,
            "error": None,
            "output_dir": str(output_dir),
            "progress": {"current": 0, "total": len(batch_inputs) if batch_inputs else 1}
        }

        if batch_inputs is not None and not batch_inputs:
            raise ValueError("batch_inputs must not be empty")
        self._cancel_events[job_id] = threading.Event()
        self._save_metadata(job_id, metadata)

        # Start job in background
        self._start_job(job_id, script_path, args, job_dir, batch_inputs)

        return {
            "status": "submitted",
            "job_id": job_id,
            "message": f"Job '{metadata['job_name']}' submitted. Use get_job_status('{job_id}') to check progress."
        }

    def _start_job(self, job_id: str, script_path: str, args: Dict, job_dir: Path, batch_inputs: List[str] = None):
        """Start job execution in background thread."""
        def run_job():
            with self._job_lock(job_id):
                metadata = self._load_metadata(job_id)
                if (
                    not metadata
                    or metadata.get("status") in _TERMINAL_STATUSES
                    or self._is_cancelled(job_id)
                ):
                    return
                metadata["status"] = JobStatus.RUNNING.value
                metadata["started_at"] = datetime.now().isoformat()
                self._save_metadata(job_id, metadata)

            try:
                if batch_inputs:
                    results = self._run_batch_job(job_id, script_path, args, job_dir, batch_inputs)
                    status = self._status_for_results(results)
                else:
                    self._run_single_job(job_id, script_path, args, job_dir)
                    status = JobStatus.COMPLETED.value

            except Exception as e:
                status = JobStatus.FAILED.value
                error = str(e)
            else:
                error = None

            finally:
                self._finish_job(job_id, status, error)
                self._running_jobs.pop(job_id, None)
                self._job_threads.pop(job_id, None)
                self._cancel_events.pop(job_id, None)

        thread = threading.Thread(target=run_job, daemon=True)
        self._job_threads[job_id] = thread
        thread.start()

    def _run_single_job(self, job_id: str, script_path: str, args: Dict, job_dir: Path):
        """Run a single job."""
        output_dir = job_dir / "outputs"
        cmd = self._build_command(script_path, args, output_dir / f"result_{job_id}")
        log_file = job_dir / "job.log"
        with open(log_file, 'w') as log:
            with self._job_lock(job_id):
                if self._is_cancelled(job_id):
                    return
                process = subprocess.Popen(
                    cmd,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    cwd=str(Path(script_path).parent),
                    preexec_fn=os.setsid  # Create new process group for easier cleanup
                )
                self._running_jobs[job_id] = process
            returncode = process.wait()

        if returncode != 0:
            raise RuntimeError(f"Process exited with code {returncode}")

    def _run_batch_job(self, job_id: str, script_path: str, args: Dict, job_dir: Path, batch_inputs: List[str]):
        """Run a batch job with multiple inputs."""
        output_dir = job_dir / "outputs"
        results = []

        for i, input_file in enumerate(batch_inputs):
            if self._is_cancelled(job_id):
                break
            # Update progress
            with self._job_lock(job_id):
                metadata = self._load_metadata(job_id)
                if not metadata or metadata.get("status") in _TERMINAL_STATUSES:
                    break
                metadata["progress"]["current"] = i
                self._save_metadata(job_id, metadata)
            # Build command for this input
            output_root = Path(args.get("output_dir")) if args.get("output_dir") else output_dir
            suffix = ".npz" if Path(script_path).name == "rna_embedding_extraction.py" else ""
            output_file = output_root / f"result_{i:03d}_{Path(input_file).stem}{suffix}"
            item_args = dict(args)
            if Path(script_path).name in {
                "mrl_prediction.py",
                "secondary_structure_prediction.py",
                "closeness_3d_prediction.py",
                "rna_embedding_extraction.py",
            }:
                item_args["output"] = str(output_file)
            cmd = self._build_command(script_path, item_args, output_file, input_file=input_file)

            # Run script for this input
            log_file = job_dir / f"job_{i:03d}.log"
            with open(log_file, 'w') as log:
                with self._job_lock(job_id):
                    if self._is_cancelled(job_id):
                        break
                    process = subprocess.Popen(
                        cmd,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        cwd=str(Path(script_path).parent),
                        preexec_fn=os.setsid
                    )
                    self._running_jobs[f"{job_id}_{i}"] = process
                returncode = process.wait()
                self._running_jobs.pop(f"{job_id}_{i}", None)

            if self._is_cancelled(job_id):
                results.append({"input": input_file, "status": "cancelled"})
                break
            if returncode == 0:
                results.append({
                    "input": input_file,
                    "output": str(output_file),
                    "status": "success"
                })
            else:
                results.append({
                    "input": input_file,
                    "status": "failed",
                    "error": f"Process exited with code {returncode}"
                })

        # Update final progress, unless cancellation is terminal.
        with self._job_lock(job_id):
            metadata = self._load_metadata(job_id)
            if metadata and metadata.get("status") not in _TERMINAL_STATUSES:
                metadata["progress"]["current"] = len(
                    [r for r in results if r["status"] in {"success", "failed"}]
                )
                self._save_metadata(job_id, metadata)

        # Save batch summary
        batch_summary = output_dir / "batch_summary.json"
        with open(batch_summary, 'w') as f:
            json.dump({
                "total_inputs": len(batch_inputs),
                "successful": len([r for r in results if r["status"] == "success"]),
                "failed": len([r for r in results if r["status"] == "failed"]),
                "cancelled": len([r for r in results if r["status"] == "cancelled"]),
                "results": results
            }, f, indent=2)
        return results

    def get_job_status(self, job_id: str) -> Dict[str, Any]:
        """Get status of a submitted job."""
        metadata = self._load_metadata(job_id)
        if not metadata:
            return {"status": "error", "error": f"Job {job_id} not found"}

        result = {
            "job_id": job_id,
            "job_name": metadata.get("job_name"),
            "status": metadata["status"],
            "submitted_at": metadata.get("submitted_at"),
            "started_at": metadata.get("started_at"),
            "completed_at": metadata.get("completed_at"),
            "progress": metadata.get("progress", {"current": 0, "total": 1})
        }

        if metadata["status"] == JobStatus.FAILED.value:
            result["error"] = metadata.get("error")

        return result

    def get_job_result(self, job_id: str) -> Dict[str, Any]:
        """Get results of a completed job."""
        metadata = self._load_metadata(job_id)
        if not metadata:
            return {"status": "error", "error": f"Job {job_id} not found"}

        if metadata["status"] != JobStatus.COMPLETED.value:
            return {
                "status": "error",
                "error": f"Job not completed. Current status: {metadata['status']}"
            }

        # Load results
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            return {"status": "error", "error": f"Invalid job id: {job_id}"}
        output_dir = job_dir / "outputs"

        # Check if batch job
        batch_summary = output_dir / "batch_summary.json"
        if batch_summary.exists():
            # Batch job - return summary
            with open(batch_summary) as f:
                batch_result = json.load(f)
            status = "success" if batch_result.get("failed", 0) == 0 and batch_result.get("cancelled", 0) == 0 else "error"
            return {"status": status, "result_type": "batch", "result": batch_result}
        else:
            # Single job - find output file
            output_files = list(output_dir.glob("*.json"))
            if output_files:
                with open(output_files[0]) as f:
                    result = json.load(f)
                return {"status": "success", "result_type": "single", "result": result}
            else:
                # No JSON output, return list of output files
                all_files = [str(f.relative_to(output_dir)) for f in output_dir.rglob("*") if f.is_file()]
                return {
                    "status": "success",
                    "result_type": "files",
                    "result": {
                        "output_directory": str(output_dir),
                        "files": all_files
                    }
                }

    def get_job_log(self, job_id: str, tail: int = 50) -> Dict[str, Any]:
        """Get log output from a job."""
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            return {"status": "error", "error": f"Invalid job id: {job_id}"}

        # Find log files
        log_files = list(job_dir.glob("*.log"))
        if not log_files:
            return {"status": "error", "error": f"No logs found for job {job_id}"}

        # Read main log file (or first log file)
        main_log = job_dir / "job.log"
        if not main_log.exists():
            main_log = log_files[0]

        with open(main_log) as f:
            lines = f.readlines()

        result = {
            "status": "success",
            "job_id": job_id,
            "log_lines": lines[-tail:] if tail > 0 else lines,
            "total_lines": len(lines),
            "log_file": str(main_log.name)
        }

        # If multiple log files (batch job), list them
        if len(log_files) > 1:
            result["additional_logs"] = [str(f.name) for f in log_files if f != main_log]

        return result

    def cancel_job(self, job_id: str) -> Dict[str, Any]:
        """Cancel a running job."""
        with self._job_lock(job_id):
            metadata = self._load_metadata(job_id)
            if not metadata:
                return {"status": "error", "error": f"Job {job_id} not found"}
            if metadata.get("status") in _TERMINAL_STATUSES:
                return {"status": "error", "error": f"Job {job_id} already {metadata.get('status')}"}
            event = self._cancel_events.get(job_id)
            if event is not None:
                event.set()

        # Cancel main job process
        if job_id in self._running_jobs:
            try:
                # Kill process group to ensure all child processes are terminated
                os.killpg(os.getpgid(self._running_jobs[job_id].pid), signal.SIGTERM)
                self._running_jobs[job_id].wait(timeout=5)
            except (subprocess.TimeoutExpired, ProcessLookupError):
                # Force kill if needed
                try:
                    os.killpg(os.getpgid(self._running_jobs[job_id].pid), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            finally:
                self._running_jobs.pop(job_id, None)

        # Cancel batch job processes
        batch_processes = [k for k in self._running_jobs.keys() if k.startswith(f"{job_id}_")]
        for batch_job_id in batch_processes:
            try:
                os.killpg(os.getpgid(self._running_jobs[batch_job_id].pid), signal.SIGTERM)
                self._running_jobs[batch_job_id].wait(timeout=2)
            except (subprocess.TimeoutExpired, ProcessLookupError):
                try:
                    os.killpg(os.getpgid(self._running_jobs[batch_job_id].pid), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            finally:
                self._running_jobs.pop(batch_job_id, None)

        self._set_terminal_status(job_id, JobStatus.CANCELLED.value)
        return {"status": "success", "message": f"Job {job_id} cancelled"}

    def list_jobs(self, status: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
        """List all jobs, optionally filtered by status."""
        jobs = []

        # Get all job directories, sorted by creation time (newest first)
        job_dirs = sorted(
            [d for d in self.jobs_dir.iterdir() if d.is_dir()],
            key=lambda x: x.stat().st_ctime,
            reverse=True
        )

        for job_dir in job_dirs[:limit]:
            metadata = self._load_metadata(job_dir.name)
            if metadata:
                if status is None or metadata["status"] == status:
                    jobs.append({
                        "job_id": metadata["job_id"],
                        "job_name": metadata.get("job_name"),
                        "status": metadata["status"],
                        "submitted_at": metadata.get("submitted_at"),
                        "script": Path(metadata.get("script", "")).name,
                        "progress": metadata.get("progress", {"current": 0, "total": 1})
                    })

        return {"status": "success", "jobs": jobs, "total": len(jobs), "showing": min(limit, len(jobs))}

    def cleanup_old_jobs(self, days: int = 7) -> Dict[str, Any]:
        """Clean up jobs older than specified days."""
        import time

        cutoff_time = time.time() - (days * 24 * 60 * 60)
        cleaned = 0

        for job_dir in self.jobs_dir.iterdir():
            if job_dir.is_dir() and job_dir.stat().st_ctime < cutoff_time:
                metadata = self._load_metadata(job_dir.name)
                if metadata and metadata["status"] in [JobStatus.COMPLETED.value, JobStatus.FAILED.value, JobStatus.CANCELLED.value]:
                    import shutil
                    shutil.rmtree(job_dir)
                    cleaned += 1

        return {"status": "success", "cleaned": cleaned, "message": f"Cleaned {cleaned} jobs older than {days} days"}

    def _job_dir(self, job_id: str) -> Optional[Path]:
        if not isinstance(job_id, str) or not _JOB_ID_RE.fullmatch(job_id):
            return None
        path = (self.jobs_dir / job_id).resolve()
        if path.parent != self.jobs_dir:
            return None
        return path

    def _build_command(self, script_path: str, args: Dict, output_target: Path,
                       input_file: Optional[str] = None) -> List[str]:
        """Build a command using only options declared by the target script."""
        script_path = str(Path(script_path).resolve())
        configured_python = os.environ.get("ERNIERNA_JOB_PYTHON")
        python = (
            configured_python
            if configured_python
            and Path(configured_python).is_file()
            and os.access(configured_python, os.X_OK)
            else sys.executable
        )
        cmd = [python, script_path]
        if input_file is not None:
            cmd.extend(["--input", str(input_file)])

        for key, value in args.items():
            if key == "output_dir" or value is None:
                continue
            if key == "embedding_type":
                continue
            if key == "mock_mode":
                cmd.append("--mock-mode" if value else "--real-mode")
                continue
            if value is False:
                continue
            flag = f"--{key.replace('_', '-')}"
            if key == "output":
                cmd.extend([flag, str(output_target)])
            elif isinstance(value, bool):
                cmd.append(flag)
            else:
                cmd.extend([flag, str(value)])

        if "output" not in args and "output_dir" not in args:
            cmd.extend(["--output", str(output_target)])
        return cmd

    def _is_cancelled(self, job_id: str) -> bool:
        event = self._cancel_events.get(job_id)
        if event is not None and event.is_set():
            return True
        metadata = self._load_metadata(job_id)
        return bool(metadata and metadata.get("status") == JobStatus.CANCELLED.value)

    @staticmethod
    def _status_for_results(results: List[Dict[str, Any]]) -> str:
        if not results:
            return JobStatus.FAILED.value
        if any(r.get("status") == "cancelled" for r in results):
            return JobStatus.CANCELLED.value
        if any(r.get("status") != "success" for r in results):
            return JobStatus.FAILED.value
        return JobStatus.COMPLETED.value

    def _set_terminal_status(self, job_id: str, status: str) -> bool:
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            return False
        with self._job_lock(job_id):
            metadata = self._load_metadata(job_id)
            if not metadata:
                return False
            if metadata.get("status") in _TERMINAL_STATUSES:
                return metadata.get("status") == status
            metadata["status"] = status
            metadata["completed_at"] = datetime.now().isoformat()
            self._save_metadata(job_id, metadata)
            return True

    def _finish_job(self, job_id: str, status: str, error: Optional[str] = None) -> None:
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            return
        with self._job_lock(job_id):
            metadata = self._load_metadata(job_id)
            if not metadata or metadata.get("status") in _TERMINAL_STATUSES:
                return
            metadata["status"] = status
            metadata["completed_at"] = datetime.now().isoformat()
            if metadata.get("batch_inputs") is None:
                progress = metadata.setdefault("progress", {"current": 0, "total": 1})
                progress["current"] = progress.get("total", 1)
            if error:
                metadata["error"] = error
            self._save_metadata(job_id, metadata)

    def _job_lock(self, job_id: str):
        return self._state_lock

    def _save_metadata(self, job_id: str, metadata: Dict):
        """Save job metadata to disk."""
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            raise ValueError(f"Invalid job id: {job_id}")
        meta_file = job_dir / "metadata.json"
        meta_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = meta_file.with_suffix(".tmp")
        temporary.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        temporary.replace(meta_file)

    def _load_metadata(self, job_id: str) -> Optional[Dict]:
        """Load job metadata from disk."""
        job_dir = self._job_dir(job_id)
        if job_dir is None:
            return None
        meta_file = job_dir / "metadata.json"
        if meta_file.exists():
            try:
                with open(meta_file) as f:
                    return json.load(f)
            except (json.JSONDecodeError, FileNotFoundError):
                return None
        return None

# Global job manager instance
job_manager = JobManager()
