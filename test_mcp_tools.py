#!/usr/bin/env python3
"""Smoke-test MCP registration and utilities with a non-zero failure status."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("ERNIERNA_JOBS_DIR", str(ROOT / "jobs-test"))


def main() -> int:
    from src.server import mcp

    tools = mcp._tool_manager._tools
    print(f"Registered tools: {len(tools)}")
    if len(tools) != 17:
        print("Expected 17 tools", file=sys.stderr)
        return 1
    result = tools["list_example_files"].fn()
    print(f"Example files: {result.get('total_files')}")
    if result.get("status") != "success" or not result.get("files"):
        print("list_example_files failed", file=sys.stderr)
        return 1
    print("MCP smoke test passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
