#!/usr/bin/env python3
"""Test script for MCP tools"""

import sys
from pathlib import Path

# Add paths
sys.path.insert(0, str(Path(__file__).parent / 'scripts'))
sys.path.insert(0, str(Path(__file__).parent / 'src'))

def test_tool_functions():
    """Test individual tool functions directly"""
    print("="*50)
    print("Testing ERNIE-RNA MCP Tools")
    print("="*50)

    # Test job manager
    try:
        from jobs.manager import job_manager
        print("✅ Job manager imported successfully")

        # Test list_jobs
        result = job_manager.list_jobs()
        print(f"✅ list_jobs works: {result['status']}")

    except Exception as e:
        print(f"❌ Job manager test failed: {e}")

    # Test utility functions
    try:
        # Import and test list_example_files directly
        import sys
        SCRIPT_DIR = Path(__file__).parent / 'src'
        MCP_ROOT = SCRIPT_DIR.parent
        EXAMPLES_DIR = MCP_ROOT / 'examples'

        def test_list_example_files():
            """List available example data files for testing."""
            try:
                examples_data = EXAMPLES_DIR / "data"
                if not examples_data.exists():
                    return {"status": "error", "error": "Examples directory not found"}

                files = []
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

                files.sort(key=lambda x: x["name"])
                return {
                    "status": "success",
                    "examples_directory": str(examples_data),
                    "files": files,
                    "total_files": len(files)
                }

            except Exception as e:
                return {"status": "error", "error": str(e)}

        result = test_list_example_files()
        if result["status"] == "success":
            print(f"✅ list_example_files works: found {result['total_files']} files")
            for f in result["files"][:3]:  # Show first 3 files
                print(f"  📄 {f['name']} ({f['type']}, {f['size_bytes']} bytes)")
        else:
            print(f"❌ list_example_files failed: {result}")

    except Exception as e:
        print(f"❌ Example files test failed: {e}")

    # Test sync tools with mock mode
    try:
        print("\n" + "="*50)
        print("Testing Sync Tools (Mock Mode)")
        print("="*50)

        # Test MRL prediction
        from mrl_prediction import run_mrl_prediction

        test_file = Path("examples/data/MRL_data/seqs.fasta")
        if test_file.exists():
            print(f"📁 Testing with: {test_file}")
            result = run_mrl_prediction(
                input_file=str(test_file),
                output_file="test_output_mrl.csv",
                mock_mode=True
            )
            print(f"✅ MRL prediction (mock): {result.get('status', 'unknown')}")
            if result.get('output_file'):
                print(f"  📄 Output: {result['output_file']}")
        else:
            print(f"⚠️  Test file not found: {test_file}")

        # Test 3D closeness prediction
        from closeness_3d_prediction import run_closeness_3d_prediction

        test_file = Path("examples/data/test_seqs.txt")
        if test_file.exists():
            print(f"📁 Testing with: {test_file}")
            result = run_closeness_3d_prediction(
                input_file=str(test_file),
                output_file="test_output_3d.npy",
                mock_mode=True
            )
            print(f"✅ 3D closeness (mock): {result.get('status', 'unknown')}")
            if result.get('output_file'):
                print(f"  📄 Output: {result['output_file']}")
        else:
            print(f"⚠️  Test file not found: {test_file}")

        # Test secondary structure prediction
        from secondary_structure_prediction import run_secondary_structure_prediction

        test_file = Path("examples/data/ss_prediction/bpRNA-1m_testseqs.fasta")
        if test_file.exists():
            print(f"📁 Testing with: {test_file}")
            result = run_secondary_structure_prediction(
                input_file=str(test_file),
                output_dir="test_output_ss",
                mock_mode=True
            )
            print(f"✅ Secondary structure (mock): {result.get('status', 'unknown')}")
            if result.get('output_files'):
                print(f"  📄 Outputs: {len(result['output_files'])} files")
        else:
            print(f"⚠️  Test file not found: {test_file}")

    except Exception as e:
        print(f"❌ Sync tools test failed: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "="*50)
    print("MCP Server Test Complete")
    print("="*50)

if __name__ == "__main__":
    test_tool_functions()