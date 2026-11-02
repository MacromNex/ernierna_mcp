"""Configuration loading shared by the script and MCP entry points."""

from pathlib import Path
from typing import Any, Dict, Optional, Union
import json


_SECTION_KEYS = ("model", "processing", "output", "general", "paths")


def load_config(config_file: Optional[Union[str, Path]]) -> Dict[str, Any]:
    """Load a JSON config and flatten the sections consumed by scripts."""
    if config_file is None:
        return {}
    path = Path(config_file).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Config file not found: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid config JSON: {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"Config must be a JSON object: {path}")
    return flatten_config(payload)


def flatten_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Promote known nested sections while retaining top-level metadata."""
    flattened: Dict[str, Any] = {}
    for section in _SECTION_KEYS:
        values = payload.get(section)
        if isinstance(values, dict):
            flattened.update(values)
    for key, value in payload.items():
        if key not in _SECTION_KEYS:
            flattened[key] = value
    return flattened
