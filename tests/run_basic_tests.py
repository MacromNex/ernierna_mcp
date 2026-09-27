#!/usr/bin/env python3
"""
Basic integration tests for ERNIE-RNA MCP server.
This script tests core functionality that can be automated.
"""

import os
import sys
import json
import tempfile
from pathlib import Path

# Setup paths
SCRIPT_DIR = Path(__file__).parent.resolve()
MCP_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(MCP_ROOT))
sys.path.insert(0, str(MCP_ROOT / "src"))
sys.path.insert(0, str(MCP_ROOT / "scripts"))
os.chdir(str(MCP_ROOT))

def test_example_files():
    """Test that example files are available."""
    print("Testing example files availability...")
    examples_dir = MCP_ROOT / "examples" / "data"

    if not examples_dir.exists():
        print("❌ Examples directory not found")
        return False

    test_files = [
        "test_seqs.txt",
        "MRL_data/seqs.fasta",
        "ss_prediction/bpRNA-1m_testseqs.fasta"
    ]

    missing_files = []
    for test_file in test_files:
        if not (examples_dir / test_file).exists():
            missing_files.append(test_file)

    if missing_files:
        print(f"❌ Missing test files: {missing_files}")
        return False

    print("✅ All required test files available")
    return True

def test_server_import():
    """Test that the server imports correctly."""
    print("Testing server import...")
    try:
        from server import mcp
        print("✅ Server imports successfully")

        # Check tool count
        tool_count = len(mcp._tool_manager._tools)
        expected_count = 17

        if tool_count != expected_count:
            print(f"❌ Expected {expected_count} tools, found {tool_count}")
            return False

        print(f"✅ All {tool_count} tools registered")
        return True

    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def test_job_manager():
    """Test that job manager is available."""
    print("Testing job manager...")
    try:
        from src.jobs.manager import job_manager
        print("✅ Job manager imports successfully")

        # Test job listing
        jobs = job_manager.list_jobs()
        print(f"✅ Job manager functional - found {jobs.get('total_jobs', 0)} jobs")
        return True

    except ImportError as e:
        print(f"❌ Job manager import error: {e}")
        return False
    except Exception as e:
        print(f"❌ Job manager error: {e}")
        return False

def test_config_files():
    """Test that config files exist."""
    print("Testing configuration files...")
    configs_dir = MCP_ROOT / "configs"

    if not configs_dir.exists():
        print("❌ Configs directory not found")
        return False

    expected_configs = [
        "rna_embedding_config.json",
        "mrl_prediction_config.json",
        "closeness_3d_config.json",
        "secondary_structure_config.json"
    ]

    missing_configs = []
    for config_file in expected_configs:
        if not (configs_dir / config_file).exists():
            missing_configs.append(config_file)

    if missing_configs:
        print(f"❌ Missing config files: {missing_configs}")
        return False

    print("✅ All configuration files available")
    return True

def test_mcp_connection():
    """Test MCP server connection via Claude CLI."""
    print("Testing MCP connection...")
    try:
        import subprocess
        result = subprocess.run(
            ["claude", "mcp", "list"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0 and "ERNIE-RNA" in result.stdout and "Connected" in result.stdout:
            print("✅ MCP server connected to Claude CLI")
            return True
        else:
            print(f"❌ MCP connection issue: {result.stdout} {result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        print("❌ MCP connection test timeout")
        return False
    except Exception as e:
        print(f"❌ MCP connection test error: {e}")
        return False

def run_all_tests():
    """Run all basic tests."""
    print("=" * 60)
    print("ERNIE-RNA MCP Server - Basic Integration Tests")
    print("=" * 60)

    tests = [
        ("Example Files", test_example_files),
        ("Server Import", test_server_import),
        ("Job Manager", test_job_manager),
        ("Config Files", test_config_files),
        ("MCP Connection", test_mcp_connection)
    ]

    results = {}
    for test_name, test_func in tests:
        print(f"\\n[{test_name}]")
        try:
            results[test_name] = test_func()
        except Exception as e:
            print(f"❌ Test error: {e}")
            results[test_name] = False

    # Summary
    print("\\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)

    passed = sum(results.values())
    total = len(results)

    for test_name, passed_test in results.items():
        status = "✅ PASS" if passed_test else "❌ FAIL"
        print(f"{test_name:20} {status}")

    print(f"\\nOverall: {passed}/{total} tests passed ({passed/total*100:.1f}%)")

    if passed == total:
        print("\\n🎉 All tests passed! MCP server is ready for manual testing.")
        return True
    else:
        print(f"\\n⚠️  {total-passed} test(s) failed. Please review and fix issues.")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)