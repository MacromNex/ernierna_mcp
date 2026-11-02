"""Runtime helpers for invoking the pinned upstream repository."""

import os
import sys
from pathlib import Path
from typing import Dict, Union


def model_python() -> str:
    """Return the interpreter that has the legacy model dependencies."""
    configured = os.environ.get("ERNIERNA_MODEL_PYTHON")
    if configured and Path(configured).is_file() and os.access(configured, os.X_OK):
        return configured
    return sys.executable


def upstream_env(script_path: Union[str, Path]) -> Dict[str, str]:
    """Build an environment that imports the upstream ``src`` package."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(script_path).resolve().parent)
    return env
