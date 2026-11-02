"""Regression tests for the 2026-10-28 ernierna_mcp audit findings."""

import argparse
import asyncio
import csv
import importlib
import json
import os
import shutil
import sys
import subprocess
import threading
import time
from pathlib import Path

import numpy as np
import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _script(name):
    return importlib.import_module(name)


def _server():
    os.environ.setdefault("ERNIERNA_JOBS_DIR", str(REPO_ROOT / "jobs-test"))
    return importlib.import_module("src.server")


def test_sync_wrapper_forwards_real_modes_and_requested_paths(tmp_path, monkeypatch):
    """BUG-ERNIERNA-001/007/009: wrapper arguments must reach the scripts."""
    server = _server()
    calls = []

    fake_embedding = importlib.import_module("rna_embedding_extraction")
    def fake_embedding_run(
        input_file=None,
        output_file=None,
        config=None,
        use_mock_mode=None,
        embedding_type=None,
    ):
        kwargs = {
            "input_file": input_file,
            "output_file": output_file,
            "config": config,
            "use_mock_mode": use_mock_mode,
            "embedding_type": embedding_type,
        }
        calls.append(kwargs)
        return {"output_file": output_file}

    monkeypatch.setattr(fake_embedding, "run_rna_embedding_extraction", fake_embedding_run)
    config = tmp_path / "embedding.json"
    config.write_text("{}")
    result = server._call_sync_tool(
        fake_embedding.run_rna_embedding_extraction,
        input_file=str(tmp_path / "input.txt"),
        output_file=str(tmp_path / "embeddings.npz"),
        config_file=str(config),
        embedding_type="attention",
        mock_mode=False,
    )
    assert result["output_file"] == str(tmp_path / "embeddings.npz")
    assert calls[-1]["output_file"] == str(tmp_path / "embeddings.npz")
    assert calls[-1]["config"]["use_mock_mode"] is False
    assert calls[-1]["use_mock_mode"] is False
    assert calls[-1]["embedding_type"] == "attention"

    fake_mrl = importlib.import_module("mrl_prediction")
    def fake_mrl_run(
        input_file=None,
        output_dir=None,
        config=None,
        use_mock_mode=None,
    ):
        kwargs = {
            "input_file": input_file,
            "output_dir": output_dir,
            "config": config,
            "use_mock_mode": use_mock_mode,
        }
        calls.append(kwargs)
        return {"output_files": {}}

    monkeypatch.setattr(fake_mrl, "run_mrl_prediction", fake_mrl_run)
    server._call_sync_tool(
        fake_mrl.run_mrl_prediction,
        input_file=str(tmp_path / "input.fasta"),
        output_file=str(tmp_path / "mrl.csv"),
        config_file=str(config),
        mock_mode=False,
    )
    assert calls[-1]["output_dir"] == str(tmp_path)
    assert calls[-1]["config"]["use_mock_mode"] is False
    assert calls[-1]["use_mock_mode"] is False


def test_missing_config_is_an_error(tmp_path):
    """BUG-ERNIERNA-007: an explicitly requested config must exist."""
    server = _server()
    with pytest.raises(FileNotFoundError):
        server._load_config(tmp_path / "missing.json")


def test_config_files_are_flattened_for_script_consumers():
    """BUG-ERNIERNA-007: shipped nested configs must map to script keys."""
    server = _server()
    config = server._load_config(REPO_ROOT / "configs" / "rna_embedding_config.json")
    assert config["checkpoint_path"].endswith("ERNIE-RNA_checkpoint/")
    assert config["embedding_dim"] == 768
    assert config["device"] == "cpu"
    assert config["use_mock_mode"] is False


def test_nested_config_cannot_reenable_mock_for_real_request():
    """BUG-ERNIERNA-001: explicit mock_mode=False wins over config defaults."""
    server = _server()
    config = server._load_config(REPO_ROOT / "configs" / "mrl_prediction_config.json")
    merged = server._merge_script_config(config, use_mock_mode=False)
    assert merged["use_mock_mode"] is False


def test_cli_nested_config_is_flattened(tmp_path):
    """BUG-ERNIERNA-007: CLI config loading uses the same flattened schema."""
    config = tmp_path / "nested.json"
    config.write_text(json.dumps({
        "model": {"embedding_dim": 64},
        "processing": {"use_mock_mode": True, "device": "cpu"},
    }))
    from lib.config import load_config

    loaded = load_config(config)
    assert loaded["embedding_dim"] == 64
    assert loaded["use_mock_mode"] is True
    assert loaded["device"] == "cpu"


def test_cli_nested_config_preserves_mock_mode(tmp_path):
    """BUG-ERNIERNA-007: CLI config file mode reaches the script call path."""
    config = tmp_path / "nested.json"
    config.write_text(json.dumps({"processing": {"use_mock_mode": True}}))
    script = _script("rna_embedding_extraction")
    input_file = REPO_ROOT / "examples/data/test_seqs.txt"
    output = tmp_path / "cli.npz"
    script.run_rna_embedding_extraction(
        input_file=input_file,
        output_file=output,
        config_file=config,
    )
    assert np.load(output).files


def test_public_3d_and_ss_tools_honor_requested_outputs(tmp_path):
    """BUG-ERNIERNA-001/009: public 3D/SS tools honor requested paths."""
    server = _server()
    tools = server.mcp._tool_manager._tools
    map_path = tmp_path / "requested_map.npy"
    r3d = tools["predict_3d_closeness"].fn(
        input_file=str(REPO_ROOT / "examples/data/test_seqs.txt"),
        output_file=str(map_path),
        mock_mode=True,
    )
    assert r3d["status"] == "success"
    assert map_path.is_file()
    assert str(map_path) in r3d["result"]["prediction_files"]["closeness_maps"]

    ss_dir = tmp_path / "requested_ss"
    rss = tools["predict_secondary_structure"].fn(
        input_file=str(REPO_ROOT / "examples/data/ss_prediction/bpRNA-1m_testseqs.fasta"),
        output_dir=str(ss_dir),
        mock_mode=True,
    )
    assert rss["status"] == "success"
    assert len(list(ss_dir.glob("*.ct"))) == 4


@pytest.mark.parametrize(
    ("embedding_type", "artifact_key", "expected_shape"),
    [
        ("cls", "cls_embeddings", (2, 768)),
        ("sequence", "token_embeddings", (2, 126, 768)),
        ("attention", "attention_maps", (2, 12, 126, 126)),
    ],
)
def test_public_embedding_tool_returns_json_serializable_metadata(
    tmp_path, embedding_type, artifact_key, expected_shape
):
    """Embedding artifacts stay in NPZ; the MCP response stays JSON-safe."""
    from fastmcp import Client

    server = _server()
    output = tmp_path / f"{embedding_type}.npz"

    async def call_tool():
        async with Client(server.mcp) as client:
            return await client.call_tool(
                "extract_rna_embeddings",
                {
                    "input_file": str(REPO_ROOT / "examples/data/test_seqs.txt"),
                    "output_file": str(output),
                    "embedding_type": embedding_type,
                    "mock_mode": True,
                },
            )

    response = asyncio.run(call_tool())
    result = response.data

    assert result["status"] == "success"
    assert output.is_file()
    with np.load(output) as archive:
        assert artifact_key in archive.files
        assert archive[artifact_key].shape == expected_shape
        assert archive[artifact_key].dtype == np.float32
    artifact = result["result"]["artifacts"][artifact_key]
    assert artifact == {
        "shape": list(expected_shape),
        "dtype": "float32",
        "format": "npz",
        "path": str(output),
    }
    json.dumps(result, allow_nan=False)


def test_public_3d_and_ss_real_mode_fails_closed(tmp_path):
    """BUG-ERNIERNA-001: 3D/SS never silently return mock in real mode."""
    server = _server()
    tools = server.mcp._tool_manager._tools
    map_path = tmp_path / "real-must-fail.npy"
    r3d = tools["predict_3d_closeness"].fn(
        input_file=str(REPO_ROOT / "examples/data/test_seqs.txt"),
        output_file=str(map_path),
        mock_mode=False,
    )
    assert r3d["status"] == "error"
    assert not map_path.exists()

    ss_dir = tmp_path / "real-must-fail-ss"
    rss = tools["predict_secondary_structure"].fn(
        input_file=str(REPO_ROOT / "examples/data/ss_prediction/bpRNA-1m_testseqs.fasta"),
        output_dir=str(ss_dir),
        mock_mode=False,
    )
    assert rss["status"] == "error"
    assert not list(ss_dir.glob("*.ct"))


def test_cli_nested_config_reaches_nested_flattening(tmp_path):
    """BUG-ERNIERNA-007: actual CLI path honors nested config precedence."""
    input_file = tmp_path / "utr.fasta"
    input_file.write_text(">seq_a\nACGUACGU\n")
    config = tmp_path / "nested_false.json"
    config.write_text(json.dumps({"processing": {"use_mock_mode": False}}))
    output_dir = tmp_path / "cli-out"
    proc = __import__("subprocess").run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts/mrl_prediction.py"),
            "--input",
            str(input_file),
            "--output",
            str(output_dir),
            "--config",
            str(config),
        ],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "scripts")},
    )
    assert proc.returncode != 0
    assert "Missing files" not in proc.stdout
    assert not (output_dir / "mrl_predictions.csv").exists()


def test_3d_real_branch_honors_requested_output(tmp_path, monkeypatch):
    """BUG-ERNIERNA-009: real 3D output is relocated to the requested path."""
    script = _script("closeness_3d_prediction")
    input_file = tmp_path / "seq.txt"
    input_file.write_text("ACGU\n")
    target = tmp_path / "requested-real.npy"

    def fake_real(input_path, output_dir, device, visualize=False):
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        np.save(Path(output_dir) / "upstream_result_closeness_pred.npy", np.eye(4))
        return True

    monkeypatch.setattr(script, "run_real_prediction", fake_real)
    result = script.run_closeness_3d_prediction(
        input_file=input_file,
        output_file=target,
        config={"use_mock_mode": False},
    )
    assert result["result"]["method"] == "real"
    assert target.is_file()
    assert str(target) in result["result"]["prediction_files"]["closeness_maps"]


def test_3d_requested_output_is_not_overwritten(tmp_path, monkeypatch):
    """BUG-ERNIERNA-009: an existing requested artifact is never replaced."""
    script = _script("closeness_3d_prediction")
    input_file = tmp_path / "seq.txt"
    input_file.write_text("ACGU\n")
    target = tmp_path / "existing.npy"
    target.write_bytes(b"keep")

    def fake_real(input_path, output_dir, device, visualize=False):
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        np.save(Path(output_dir) / "upstream_result_closeness_pred.npy", np.eye(4))
        return True

    monkeypatch.setattr(script, "run_real_prediction", fake_real)
    with pytest.raises(RuntimeError, match="already exists"):
        script.run_closeness_3d_prediction(
            input_file=input_file,
            output_file=target,
            config={"use_mock_mode": False},
        )
    assert target.read_bytes() == b"keep"


def test_3d_requested_output_can_equal_upstream_name(tmp_path, monkeypatch):
    """BUG-ERNIERNA-009: matching upstream/requested paths are not self-conflicts."""
    script = _script("closeness_3d_prediction")
    input_file = tmp_path / "seqs.fasta"
    input_file.write_text(">first\nACGU\n")
    output_dir = tmp_path / "maps"
    output_dir.mkdir()
    target = output_dir / "first_closeness_pred.npy"

    def fake_real(input_path, output_dir, device, visualize=False):
        np.save(target, np.eye(4))
        return True

    monkeypatch.setattr(script, "run_real_prediction", fake_real)
    result = script.run_closeness_3d_prediction(
        input_file=input_file,
        output_file=target,
        config={"use_mock_mode": False},
    )
    assert target.is_file()
    assert result["result"]["prediction_files"]["closeness_maps"] == [str(target)]


def test_3d_requested_output_targets_first_sequence(tmp_path, monkeypatch):
    """BUG-ERNIERNA-009: a single output request maps to input sequence one."""
    script = _script("closeness_3d_prediction")
    input_file = tmp_path / "seqs.fasta"
    input_file.write_text(">first\nACGU\n>second\nGGC\n")
    output_dir = tmp_path / "maps"
    output_dir.mkdir()
    target = tmp_path / "requested.npy"

    def fake_real(input_path, output_dir, device, visualize=False):
        np.save(Path(output_dir) / "second_closeness_pred.npy", np.eye(3))
        np.save(Path(output_dir) / "first_closeness_pred.npy", np.eye(4))
        return True

    monkeypatch.setattr(script, "run_real_prediction", fake_real)
    result = script.run_closeness_3d_prediction(
        input_file=input_file,
        output_file=target,
        config={"use_mock_mode": False},
    )
    assert np.load(target).shape == (4, 4)
    assert str(target) in result["result"]["prediction_files"]["closeness_maps"]


def test_mrl_requested_output_is_created(tmp_path):
    """BUG-ERNIERNA-009: MRL writes the exact requested CSV path."""
    server = _server()
    target = tmp_path / "exact.csv"
    result = server.mcp._tool_manager._tools["predict_mrl"].fn(
        input_file=str(REPO_ROOT / "examples/data/MRL_data/seqs.fasta"),
        output_file=str(target),
        mock_mode=True,
    )
    assert result["status"] == "success"
    assert target.is_file()
    assert result["result"]["output_files"]["csv"] == str(target)


def test_job_id_must_not_escape_jobs_root(tmp_path):
    """BUG-ERNIERNA-006: job identifiers are not path fragments."""
    from src.jobs.manager import JobManager

    jobs_root = tmp_path / "jobs"
    outside = tmp_path / "outside"
    jobs_root.mkdir()
    outside.mkdir()
    (outside / "metadata.json").write_text(
        json.dumps({"job_id": "outside", "job_name": "OUTSIDE", "status": "completed"})
    )
    manager = JobManager(jobs_root)
    for job_id in ("../outside", "/etc", "a/b"):
        assert manager.get_job_status(job_id)["status"] == "error"
        assert manager.cancel_job(job_id)["status"] == "error"
    assert json.loads((outside / "metadata.json").read_text())["status"] == "completed"


def test_embedding_script_help_does_not_import_torch(tmp_path, monkeypatch):
    """BUG-ERNIERNA-010: mock/help must work without torch installed."""
    code = (
        "import sys; "
        "sys.modules['torch'] = None; "
        f"sys.path.insert(0, {str(SCRIPTS_DIR)!r}); "
        "import rna_embedding_extraction; "
        "print('ok')"
    )
    import subprocess

    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(SCRIPTS_DIR)},
    )
    assert proc.returncode == 0, proc.stderr
    assert "ok" in proc.stdout


def test_script_parsers_reject_invalid_rna_and_duplicate_names(tmp_path):
    """BUG-ERNIERNA-008: parser checks characters and output collisions."""
    from scripts.lib.parsers import read_fasta

    invalid = tmp_path / "invalid.fasta"
    invalid.write_text(">bad\nACGUZZZ###\n")
    with pytest.raises(ValueError):
        read_fasta(invalid)

    duplicate = tmp_path / "duplicate.fasta"
    duplicate.write_text(">dup\nACGU\n>dup\nGGCC\n")
    with pytest.raises(ValueError):
        read_fasta(duplicate)
    from closeness_3d_prediction import load_sequences

    with pytest.raises(ValueError):
        load_sequences(invalid)


def test_parse_sequences_detects_fasta_after_leading_comment(tmp_path):
    """FASTA detection ignores leading empty/comment lines."""
    from scripts.lib.parsers import parse_sequences

    fixture = tmp_path / "sequences.data"
    fixture.write_text("# generated fixture\n\n>first\nACGU\n>second\nGGCC\n")

    assert [sequence for _, sequence in parse_sequences(fixture)] == ["ACGU", "GGCC"]


def test_batch_embedding_output_is_an_npz_file(tmp_path):
    """BUG-ERNIERNA-002: embedding output is a file path, not a directory."""
    from src.jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    target = tmp_path / "outputs" / "result_000_input.npz"
    cmd = manager._build_command(
        str(REPO_ROOT / "scripts" / "rna_embedding_extraction.py"),
        {"output": str(target), "mock_mode": True},
        target,
        input_file=str(tmp_path / "input.txt"),
    )
    index = cmd.index("--output")
    assert cmd[index + 1].endswith(".npz")
    assert "--embedding-type" not in cmd
    assert "--embedding_type" not in cmd


def test_public_embedding_tool_accepts_fasta_records(tmp_path):
    """Embedding inputs support the FASTA files advertised by its batch tool."""
    server = _server()
    output = tmp_path / "fasta-embeddings.npz"
    result = server.mcp._tool_manager._tools["extract_rna_embeddings"].fn(
        input_file=str(REPO_ROOT / "examples/data/MRL_data/seqs.fasta"),
        output_file=str(output),
        mock_mode=True,
    )

    assert result["status"] == "success"
    with np.load(output) as archive:
        assert archive["cls_embeddings"].shape == (2, 768)
        assert archive["sequence_lengths"].tolist() == [248, 212]


def test_real_embedding_uses_normalized_text_and_explicit_layer_contract(
    tmp_path, monkeypatch
):
    """Real embedding upstream receives header-free text and stable layer args."""
    embedding = _script("rna_embedding_extraction")
    input_file = tmp_path / "seqs.fasta"
    input_file.write_text(">first\nACGU\n>second\nGGCC\n")
    checkpoint_dir = tmp_path / "checkpoints"
    checkpoint_dir.mkdir()
    model = checkpoint_dir / "ERNIE-RNA_pretrain.pt"
    model.write_bytes(b"x")
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    seen = {}

    def fake_run(cmd, **kwargs):
        upstream_input = Path(cmd[cmd.index("--seqs_path") + 1])
        seen["input"] = upstream_input.read_text()
        seen["cmd"] = cmd
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(
        embedding, "get_repo_script_path", lambda: tmp_path / "extract_embedding.py"
    )

    assert embedding.run_real_prediction(
        input_file,
        output_dir,
        {
            "checkpoint_path": str(checkpoint_dir),
            "model_filename": model.name,
            "device": "cpu",
        },
    )
    assert seen["input"] == "ACGU\nGGCC\n"
    cmd = seen["cmd"]
    assert cmd[cmd.index("--layer_idx_emb") + 1] == "11"
    assert cmd[cmd.index("--layer_idx_attn") + 1] == "11"
    assert cmd[cmd.index("--head_idx_attn") + 1] == "12"


def test_real_embedding_arrays_match_mock_shape_contract():
    """Real arrays normalize to the documented CLS/sequence/attention ranks."""
    embedding = _script("rna_embedding_extraction")
    cls_embeddings, token_embeddings, attention_maps = embedding.normalize_real_embeddings(
        np.ones((2, 12, 768)),
        np.ones((2, 12, 6, 768)),
        np.ones((2, 156, 6, 6)),
    )
    assert cls_embeddings.shape == (2, 768)
    assert token_embeddings.shape == (2, 6, 768)
    assert attention_maps.shape == (2, 12, 6, 6)
    assert cls_embeddings.dtype == np.float32


def test_embedding_type_is_validated_and_selected(tmp_path):
    """BUG-ERNIERNA-001: embedding_type changes the persisted representation."""
    embedding = _script("rna_embedding_extraction")
    input_file = REPO_ROOT / "examples/data/test_seqs.txt"
    output = tmp_path / "attention.npz"
    embedding.run_rna_embedding_extraction(
        input_file=input_file,
        output_file=output,
        config={"use_mock_mode": True, "embedding_type": "attention"},
    )
    keys = set(np.load(output).files)
    assert "attention_maps" in keys
    assert "cls_embeddings" not in keys
    with pytest.raises(ValueError):
        embedding.select_embeddings(
            {"cls_embeddings": np.zeros(1), "sequence_lengths": [], "sequences": []},
            "invalid",
        )


def test_embedding_cli_accepts_documented_embedding_type(tmp_path):
    """The documented `--embedding-type` option reaches script selection."""
    output = tmp_path / "attention.npz"
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "rna_embedding_extraction.py"),
            "--input",
            str(REPO_ROOT / "examples/data/test_seqs.txt"),
            "--output",
            str(output),
            "--embedding-type",
            "attention",
            "--mock-mode",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(SCRIPTS_DIR)},
    )

    assert proc.returncode == 0, proc.stderr
    with np.load(output) as archive:
        assert "attention_maps" in archive.files
        assert "cls_embeddings" not in archive.files


def test_real_mode_with_missing_models_never_falls_back_to_mock(tmp_path):
    """BUG-ERNIERNA-001/005: explicit real mode fails closed."""
    server = _server()
    input_file = REPO_ROOT / "examples/data/MRL_data/seqs.fasta"
    config_file = tmp_path / "missing-assets.json"
    config_file.write_text(
        json.dumps(
            {
                "model": {
                    "bert_checkpoint": str(tmp_path / "missing-bert.pt"),
                    "mrl_model_checkpoint": str(tmp_path / "missing-mrl.pt"),
                    "scaler_path": str(tmp_path / "missing-scaler.save"),
                },
                "processing": {"use_mock_mode": False, "device": "cpu"},
            }
        )
    )
    result = server.mcp._tool_manager._tools["predict_mrl"].fn(
        input_file=str(input_file),
        output_file=str(tmp_path / "mrl.csv"),
        config_file=str(config_file),
        mock_mode=False,
    )
    assert result["status"] == "error"
    assert "mock" not in result.get("error", "").lower()
    assert not (tmp_path / "mrl.csv").exists()


def test_secondary_structure_mock_produces_unique_artifacts(tmp_path):
    """BUG-ERNIERNA-008: successful response paths must exist and be unique."""
    script = _script("secondary_structure_prediction")
    input_file = REPO_ROOT / "examples" / "data" / "ss_prediction" / "bpRNA-1m_testseqs.fasta"
    result = script.run_secondary_structure_prediction(
        input_file=input_file,
        output_dir=tmp_path / "ss",
        config={"use_mock_mode": True},
    )
    files = result["result"]["prediction_files"]
    all_paths = files["fine_tuned"] + files["zero_shot"]
    assert len(all_paths) == len(set(all_paths))
    assert all(Path(path).is_file() for path in all_paths)


def test_secondary_structure_duplicate_headers_do_not_collide(tmp_path):
    """BUG-ERNIERNA-008: duplicate headers are rejected, not overwritten."""
    script = _script("secondary_structure_prediction")
    fixture = tmp_path / "duplicate.fasta"
    fixture.write_text(">dup\nACGU\n>dup\nGGCC\n")
    with pytest.raises(ValueError):
        script.run_secondary_structure_prediction(
            input_file=fixture,
            output_dir=tmp_path / "ss",
            config={"use_mock_mode": True},
        )
    assert not list((tmp_path / "ss").glob("*.ct"))


def test_mrl_real_output_is_parsed_and_not_overwritten(tmp_path, monkeypatch):
    """BUG-ERNIERNA-005: successful subprocess output is authoritative."""
    mrl = _script("mrl_prediction")
    input_file = tmp_path / "utr.fasta"
    input_file.write_text(">seq_a\nACGUACGU\n")
    model_files = []
    for name in ("bert.pt", "model.pt", "scaler.save"):
        path = tmp_path / name
        path.write_bytes(b"fixture")
        model_files.append(path)

    def fake_real(input_path, output_dir, config):
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        (Path(output_dir) / "prediction.txt").write_text(
            f"{'ACGUACGU'}\t1.234567\n"
        )
        return True

    monkeypatch.setattr(mrl, "run_real_prediction", fake_real)
    result = mrl.run_mrl_prediction(
        input_file=input_file,
        output_dir=tmp_path / "out",
        config={
            "use_mock_mode": False,
            "bert_checkpoint": str(model_files[0]),
            "mrl_model_checkpoint": str(model_files[1]),
            "scaler_path": str(model_files[2]),
        },
    )
    assert result["result"]["method"] == "real"
    assert (tmp_path / "out" / "prediction.txt").read_text().strip() == "ACGUACGU\t1.234567"
    assert result["result"]["predictions"][0]["mrl_score"] == 1.234567
    assert "Confidence:" not in (tmp_path / "out" / "mrl_detailed_results.txt").read_text()
    rows = list(csv.DictReader(open(tmp_path / "out" / "mrl_predictions.csv")))
    assert float(rows[0]["mrl_score"]) == 1.234567


def test_batch_failure_is_not_success(tmp_path):
    """BUG-ERNIERNA-003: a failed batch cannot be returned as success."""
    from src.jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    results = [
        {"input": "ok.txt", "status": "success"},
        {"input": "bad.txt", "status": "failed"},
    ]
    assert manager._status_for_results(results) == "failed"
    assert manager._status_for_results([{"status": "failed"}]) == "failed"
    assert manager._status_for_results([{"status": "success"}]) == "completed"


def test_cancelled_status_cannot_be_overwritten(tmp_path):
    """BUG-ERNIERNA-004: cancellation is a terminal state."""
    from src.jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    job_id = "cancelme"
    job_dir = tmp_path / "jobs" / job_id
    job_dir.mkdir(parents=True)
    manager._save_metadata(
        job_id,
        {
            "job_id": job_id,
            "job_name": "cancelme",
            "status": "running",
            "progress": {"current": 0, "total": 2},
        },
    )
    assert manager._set_terminal_status(job_id, "cancelled") is True
    manager._finish_job(job_id, "completed")
    assert manager.get_job_status(job_id)["status"] == "cancelled"


def test_completed_single_job_reports_full_progress(tmp_path):
    """Terminal single jobs must not remain at zero progress."""
    from src.jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    job_id = "singlejob"
    job_dir = tmp_path / "jobs" / job_id
    job_dir.mkdir(parents=True)
    manager._save_metadata(
        job_id,
        {
            "job_id": job_id,
            "job_name": "singlejob",
            "script": "script.py",
            "args": {},
            "batch_inputs": None,
            "status": "running",
            "progress": {"current": 0, "total": 1},
        },
    )

    manager._finish_job(job_id, "completed")

    status = manager.get_job_status(job_id)
    assert status["status"] == "completed"
    assert status["progress"] == {"current": 1, "total": 1}


def test_cancelled_status_survives_progress_save_race(tmp_path, monkeypatch):
    """Cancellation cannot be overwritten by a stale batch-progress save."""
    from src.jobs.manager import JobManager

    class RaceManager(JobManager):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.paused = threading.Event()
            self.resume = threading.Event()
            self.armed = True

        def _save_metadata(self, job_id, metadata):
            if (
                self.armed
                and metadata.get("status") == "running"
                and metadata.get("progress", {}).get("current") == 1
            ):
                self.armed = False
                self.paused.set()
                self.resume.wait(timeout=5)
            return super()._save_metadata(job_id, metadata)

    script = tmp_path / "fast.py"
    script.write_text(
        "import argparse, pathlib, time\n"
        "p=argparse.ArgumentParser(); p.add_argument('--input'); p.add_argument('--output')\n"
        "a=p.parse_args(); time.sleep(0.1); pathlib.Path(a.output).write_text('ok')\n"
    )
    manager = RaceManager(tmp_path / "jobs")
    monkeypatch.setenv("ERNIERNA_JOB_PYTHON", sys.executable)
    submitted = manager.submit_job(
        script_path=str(script),
        args={"output": str(tmp_path / "output")},
        batch_inputs=[str(tmp_path / "one.txt"), str(tmp_path / "two.txt")],
    )
    job_id = submitted["job_id"]
    assert manager.paused.wait(timeout=5)

    cancel_result = {}

    def cancel():
        cancel_result.update(manager.cancel_job(job_id))

    cancel_thread = threading.Thread(target=cancel)
    cancel_thread.start()
    manager.resume.set()
    cancel_thread.join(timeout=5)

    assert cancel_result.get("status") == "success"
    assert manager.get_job_status(job_id)["status"] == "cancelled"


def test_job_manager_ignores_missing_python_override(tmp_path, monkeypatch):
    """A stale legacy interpreter variable must not break mock async jobs."""
    from src.jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    monkeypatch.setenv("ERNIERNA_JOB_PYTHON", str(tmp_path / "missing" / "python"))
    cmd = manager._build_command(
        str(tmp_path / "script.py"),
        {"mock_mode": True},
        tmp_path / "out.npz",
    )
    assert cmd[0] == sys.executable


def test_run_server_discards_missing_legacy_interpreter(tmp_path):
    """run_server.sh must not export nonexistent legacy interpreter paths."""
    root = tmp_path / "project"
    (root / "env" / "bin").mkdir(parents=True)
    shutil.copy(REPO_ROOT / "run_server.sh", root / "run_server.sh")
    capture = tmp_path / "capture.txt"
    fake_python = root / "env" / "bin" / "python"
    fake_python.write_text(
        "#!/bin/bash\n"
        "printf '%s|%s\\n' \"${ERNIERNA_MODEL_PYTHON-unset}\" "
        "\"${ERNIERNA_JOB_PYTHON-unset}\" > \"$ERNIERNA_TEST_CAPTURE\"\n"
    )
    fake_python.chmod(0o755)
    proc = subprocess.run(
        ["bash", str(root / "run_server.sh")],
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "ERNIERNA_MODEL_PYTHON": str(tmp_path / "missing" / "model-python"),
            "ERNIERNA_JOB_PYTHON": str(tmp_path / "missing" / "job-python"),
            "ERNIERNA_TEST_CAPTURE": str(capture),
        },
    )
    assert proc.returncode == 0, proc.stderr
    assert capture.read_text().strip() == "unset|unset"


def test_cancel_running_batch_stops_following_items(tmp_path, monkeypatch):
    """BUG-ERNIERNA-004: a running batch does not start later inputs after cancel."""
    from src.jobs.manager import JobManager

    script = tmp_path / "slow.py"
    script.write_text(
        "import argparse, pathlib, time\n"
        "p=argparse.ArgumentParser(); p.add_argument('--input'); p.add_argument('--output')\n"
        "a=p.parse_args(); time.sleep(1)\n"
        "pathlib.Path(a.output).write_text('x')\n"
    )
    manager = JobManager(tmp_path / "jobs")
    monkeypatch.setenv("ERNIERNA_JOB_PYTHON", sys.executable)
    output_root = tmp_path / "job-output"
    submitted = manager.submit_job(
        script_path=str(script),
        args={"output": str(output_root)},
        batch_inputs=[str(tmp_path / "one.txt"), str(tmp_path / "two.txt")],
    )
    job_id = submitted["job_id"]
    deadline = time.time() + 5
    while time.time() < deadline:
        if manager.get_job_status(job_id)["status"] == "running":
            break
        time.sleep(0.02)
    assert manager.cancel_job(job_id)["status"] == "success"
    time.sleep(1.6)
    assert manager.get_job_status(job_id)["status"] == "cancelled"
    job_dir = tmp_path / "jobs" / job_id
    assert len(list(job_dir.glob("job_*.log"))) == 1
    assert not (output_root.parent / f"result_001_two.json").exists()


def test_batch_failure_persists_failed_status(tmp_path, monkeypatch):
    """BUG-ERNIERNA-003: a failing batch persists failed, not success."""
    from src.jobs.manager import JobManager

    script = tmp_path / "fail.py"
    script.write_text("import sys; sys.exit(3)\n")
    manager = JobManager(tmp_path / "jobs")
    monkeypatch.setenv("ERNIERNA_JOB_PYTHON", sys.executable)
    result = manager.submit_job(
        script_path=str(script),
        args={"output": str(tmp_path / "outputs")},
        batch_inputs=[str(tmp_path / "bad.txt")],
    )
    deadline = time.time() + 5
    while time.time() < deadline:
        status = manager.get_job_status(result["job_id"])
        if status["status"] in {"completed", "failed", "cancelled"}:
            break
        time.sleep(0.02)
    assert status["status"] == "failed"
    assert manager.get_job_result(result["job_id"])["status"] == "error"


def test_batch_execution_uses_real_script_entrypoint(tmp_path, monkeypatch):
    """BUG-ERNIERNA-002: async child accepts script CLI and creates output."""
    from src.jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    monkeypatch.setenv("ERNIERNA_JOB_PYTHON", sys.executable)
    result = manager.submit_job(
        script_path=str(REPO_ROOT / "scripts/secondary_structure_prediction.py"),
        args={"dataset": "bpRNA-1m", "mock_mode": True},
        batch_inputs=[str(REPO_ROOT / "examples/data/ss_prediction/bpRNA-1m_testseqs.fasta")],
    )
    deadline = time.time() + 10
    while time.time() < deadline:
        status = manager.get_job_status(result["job_id"])
        if status["status"] in {"completed", "failed", "cancelled"}:
            break
        time.sleep(0.05)
    assert status["status"] == "completed"
    summary = manager.get_job_result(result["job_id"])["result"]
    declared = Path(summary["results"][0]["output"])
    assert declared.is_dir()
    assert list(declared.glob("*.ct"))


def test_async_commands_use_script_cli_names(tmp_path):
    """BUG-ERNIERNA-002: generated child commands match argparse definitions."""
    from src.jobs.manager import JobManager

    manager = JobManager(tmp_path / "jobs")
    cmd = manager._build_command(
        str(REPO_ROOT / "scripts" / "secondary_structure_prediction.py"),
        {
            "input": str(REPO_ROOT / "examples/data/ss_prediction/bpRNA-1m_testseqs.fasta"),
            "dataset": "bpRNA-1m",
            "mock_mode": True,
        },
        str(tmp_path / "ss"),
    )
    assert cmd[0] == sys.executable
    assert "--output" in cmd
    assert "--mock-mode" in cmd
    assert "--output_dir" not in cmd
    assert "--mock_mode" not in cmd


def test_setup_scripts_have_fail_fast_and_real_assertions():
    """BUG-ERNIERNA-011: bundled shell tests cannot report success on failure."""
    test_scripts = (REPO_ROOT / "test_scripts.sh").read_text()
    assert "set -euo pipefail" in test_scripts
    assert "python scripts/" not in test_scripts.split("set -euo pipefail", 1)[1].replace(
        '"${PYTHON:-$PYTHON}" scripts/', ""
    )
    quick_setup = (REPO_ROOT / "quick_setup.sh").read_text()
    lock = (REPO_ROOT / "requirements.lock").read_text()
    assert "requirements.lock" in quick_setup
    assert "fastmcp==2.14.7" in lock
    assert "loguru==" in lock
    assert "numpy==" in lock


def test_bootstrap_assets_clones_pinned_upstream(tmp_path):
    """Clean clones can materialize the pinned upstream repository."""
    source = tmp_path / "upstream-source"
    source.mkdir()
    (source / "environment.yml").write_text("name: ernie-rna-test\n")
    subprocess.run(["git", "init", "-q"], cwd=source, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=source, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=source, check=True)
    subprocess.run(["git", "add", "environment.yml"], cwd=source, check=True)
    subprocess.run(["git", "commit", "-qm", "fixture"], cwd=source, check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()
    destination = tmp_path / "repo" / "ERNIE-RNA"

    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "bootstrap_assets.py"),
            "upstream",
            "--repository",
            str(source),
            "--commit",
            commit,
            "--destination",
            str(destination),
        ],
        capture_output=True,
        text=True,
    )

    assert proc.returncode == 0, proc.stderr
    assert (destination / "environment.yml").is_file()
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=destination, text=True).strip() == commit


def test_bootstrap_assets_verifies_local_checkpoint_sources(tmp_path):
    """Checkpoint bootstrap supports offline sources and SHA-256 verification."""
    source_dir = tmp_path / "downloads"
    source_dir.mkdir()
    payload = source_dir / "model.pt"
    payload.write_bytes(b"model-data")
    digest = __import__("hashlib").sha256(payload.read_bytes()).hexdigest()
    manifest = tmp_path / "assets.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "upstream": {"repository": "unused", "commit": "unused"},
                "files": [
                    {
                        "name": "model.pt",
                        "destination": "checkpoint/ERNIE-RNA_checkpoint/model.pt",
                        "sha256": digest,
                        "core": True,
                    }
                ],
            }
        )
    )
    root = tmp_path / "project"
    root.mkdir()

    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "bootstrap_assets.py"),
            "checkpoints",
            "--manifest",
            str(manifest),
            "--source-dir",
            str(source_dir),
            "--root",
            str(root),
            "--core",
        ],
        capture_output=True,
        text=True,
    )

    assert proc.returncode == 0, proc.stderr
    installed = root / "checkpoint" / "ERNIE-RNA_checkpoint" / "model.pt"
    assert installed.read_bytes() == b"model-data"


def test_bootstrap_assets_rejects_bad_checksum(tmp_path):
    """Checkpoint bootstrap never installs content with the wrong SHA-256."""
    source_dir = tmp_path / "downloads"
    source_dir.mkdir()
    (source_dir / "model.pt").write_bytes(b"tampered")
    manifest = tmp_path / "assets.json"
    manifest.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "upstream": {"repository": "unused", "commit": "unused"},
                "files": [
                    {
                        "name": "model.pt",
                        "destination": "checkpoint/model.pt",
                        "sha256": "0" * 64,
                        "core": True,
                    }
                ],
            }
        )
    )

    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "bootstrap_assets.py"),
            "checkpoints",
            "--manifest",
            str(manifest),
            "--source-dir",
            str(source_dir),
            "--root",
            str(tmp_path / "project"),
            "--core",
        ],
        capture_output=True,
        text=True,
    )

    assert proc.returncode != 0
    assert not (tmp_path / "project" / "checkpoint" / "model.pt").exists()


def test_quick_setup_bootstraps_upstream_in_a_clean_tree(tmp_path):
    """The quick setup path must not require pre-existing ignored assets."""
    project = tmp_path / "project"
    (project / "scripts").mkdir(parents=True)
    (project / "configs").mkdir()
    shutil.copy(REPO_ROOT / "quick_setup.sh", project / "quick_setup.sh")
    shutil.copy(REPO_ROOT / "requirements.lock", project / "requirements.lock")
    shutil.copy(REPO_ROOT / "scripts" / "bootstrap_assets.py", project / "scripts")
    shutil.copy(REPO_ROOT / "configs" / "model_assets.json", project / "configs")

    source = tmp_path / "upstream-source"
    source.mkdir()
    (source / "environment.yml").write_text("name: ernie-rna-test\n")
    subprocess.run(["git", "init", "-q"], cwd=source, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=source, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=source, check=True)
    subprocess.run(["git", "add", "environment.yml"], cwd=source, check=True)
    subprocess.run(["git", "commit", "-qm", "fixture"], cwd=source, check=True)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source, text=True).strip()

    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    fake_mamba = fake_bin / "mamba"
    fake_mamba.write_text(
        "#!/bin/bash\n"
        "set -e\n"
        "if [ \"$1\" = create ]; then\n"
        "  mkdir -p env/bin\n"
        "  printf '#!/bin/bash\\nexit 0\\n' > env/bin/pip\n"
        "  chmod +x env/bin/pip\n"
        "elif [ \"$1\" = env ] && [ \"$2\" = create ]; then\n"
        "  test -f repo/ERNIE-RNA/environment.yml\n"
        "  mkdir -p env_py39/bin\n"
        "  printf '#!/bin/bash\\nexit 0\\n' > env_py39/bin/python\n"
        "  chmod +x env_py39/bin/python\n"
        "fi\n"
    )
    fake_mamba.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{fake_bin}:{os.environ['PATH']}",
        "ERNIERNA_UPSTREAM_REPOSITORY": str(source),
        "ERNIERNA_UPSTREAM_COMMIT": commit,
    }
    proc = subprocess.run(
        ["bash", "quick_setup.sh"],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
    )

    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert (project / "repo" / "ERNIE-RNA" / "environment.yml").is_file()
    assert (project / "env_py39" / "bin" / "python").is_file()


def test_readme_fastmcp_install_command_uses_existing_runtime_contract():
    """README install commands must use real files and the legacy interpreter."""
    readme = (REPO_ROOT / "README.md").read_text()
    quick_setup = (REPO_ROOT / "quick_setup.sh").read_text()

    assert "--with-requirements requirements.txt" not in readme
    assert "--with-requirements requirements.lock" in readme
    assert "--python 3.10" in readme
    assert "ERNIERNA_MODEL_PYTHON" in readme
    assert "ERNIERNA_JOB_PYTHON" in readme
    assert 'export ERNIERNA_MODEL_PYTHON="$(pwd)/env_py39/bin/python"' in readme
    assert "scripts/bootstrap_assets.py" in readme
    assert "--with-checkpoints" in readme
    assert "repo/ERNIE-RNA/environment.yml" in quick_setup
    assert "env_py39/bin/python" in quick_setup


def test_readme_documents_submit_default_modes_accurately():
    """README must not claim every tool defaults to mock mode."""
    readme = (REPO_ROOT / "README.md").read_text()
    assert "All tools default to mock mode" not in readme
    assert "submit_secondary_structure_prediction" in readme
    assert "submit_batch_secondary_structure" in readme
    assert "default to real" in readme.lower()


def test_tracked_docs_do_not_advertise_obsolete_commands():
    """Tracked documentation must not retain known-broken commands or paths."""
    readme = (REPO_ROOT / "README.md").read_text()
    assert "claude mcp add ERNIE-RNA -- $(pwd)/run_server.sh" not in readme
    assert "Batch RNA embedding extraction | Multiple .txt/.fasta files" in readme

    info = json.loads((REPO_ROOT / "reports" / "readme_info.json").read_text())
    fastmcp_option = next(
        option for option in info["installation"]["mcp_options"]
        if option["method"] == "fastmcp"
    )
    manual_option = next(
        option for option in info["installation"]["mcp_options"]
        if option["method"] == "manual"
    )
    assert fastmcp_option["command"].startswith("fastmcp install claude-code")
    assert "requirements.lock" in fastmcp_option["command"]
    assert manual_option["command"] == 'claude mcp add ERNIE-RNA -- "$(pwd)/run_server.sh"'
    embedding_info = next(
        tool for tool in info["tools"]["sync_tools"]
        if tool["name"] == "extract_rna_embeddings"
    )
    assert embedding_info["input_format"] == "Plain text or FASTA"
    scripts_readme = (REPO_ROOT / "scripts" / "README.md").read_text()
    assert "Text or FASTA file with RNA sequences" in scripts_readme
    step5 = (REPO_ROOT / "reports" / "step5_scripts.md").read_text()
    assert "| input_file | file | txt/fasta | RNA sequences |" in step5
    step3 = (REPO_ROOT / "reports" / "step3_use_cases.md").read_text()
    assert "| input_file | file | Text or FASTA file with RNA sequences |" in step3

    step7 = (REPO_ROOT / "reports" / "step7_integration.md").read_text()
    assert "claude mcp add ERNIE-RNA -- $(pwd)/run_server.sh" not in step7
    assert "PYTHONPATH=\"$(pwd)\" env/bin/python src/server.py" in step7
    assert not any(
        line.strip() == "env/bin/python src/server.py"
        for line in step7.splitlines()
    )
    step6 = (REPO_ROOT / "reports" / "step6_mcp_tools.md").read_text()
    assert "Batch RNA embedding extraction | Multiple .txt/.fasta files" in step6

    status = (REPO_ROOT / "INTEGRATION_STATUS.md").read_text()
    assert "ACCEPTANCE_STATUS.md" in status
    assert "/root/workspace/review report" not in status
    assert (REPO_ROOT / "ACCEPTANCE_STATUS.md").is_file()


def test_run_server_uses_legacy_python_for_real_models():
    """BUG-ERNIERNA-005: normal server startup targets the model environment."""
    run_server = (REPO_ROOT / "run_server.sh").read_text()
    assert "ERNIERNA_MODEL_PYTHON" in run_server
    assert "ERNIERNA_JOB_PYTHON" in run_server
    assert "env_py39/bin/python" in run_server


def test_test_scripts_propagates_missing_interpreter(tmp_path):
    """BUG-ERNIERNA-011: bundled test script must fail, never print success."""
    env = {**os.environ, "PYTHON": str(tmp_path / "missing-python")}
    proc = __import__("subprocess").run(
        ["bash", str(REPO_ROOT / "test_scripts.sh")],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(REPO_ROOT),
    )
    assert proc.returncode != 0
    assert "All tests completed" not in proc.stdout


def test_test_scripts_reports_success_after_assertions():
    """The script smoke test must not print success before output checks."""
    lines = (REPO_ROOT / "test_scripts.sh").read_text().splitlines()
    success_index = next(
        index for index, line in enumerate(lines)
        if "All tests completed" in line
    )
    last_assertion = max(
        index for index, line in enumerate(lines)
        if line.startswith("test -f results/script_tests/")
    )
    assert success_index > last_assertion


def test_smoke_script_propagates_import_failure(tmp_path):
    """BUG-ERNIERNA-011: smoke script cannot report success after import failure."""
    broken_root = tmp_path / "broken"
    broken_root.mkdir()
    (broken_root / "src").symlink_to(REPO_ROOT / "src", target_is_directory=True)
    (broken_root / "scripts").symlink_to(REPO_ROOT / "scripts", target_is_directory=True)
    (broken_root / "test_mcp_tools.py").write_text(
        (REPO_ROOT / "test_mcp_tools.py").read_text().replace(
            "from src.server import mcp", "raise ImportError('forced smoke failure')"
        )
    )
    proc = __import__("subprocess").run(
        [sys.executable, str(broken_root / "test_mcp_tools.py")],
        cwd=str(broken_root),
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(broken_root)},
    )
    assert proc.returncode != 0
    assert "MCP smoke test passed" not in proc.stdout


def test_real_cli_commands_match_upstream_argparse(tmp_path, monkeypatch):
    """BUG-ERNIERNA-005: real commands use the upstream option names and types."""
    import subprocess

    embedding = _script("rna_embedding_extraction")
    ss = _script("secondary_structure_prediction")
    closeness = _script("closeness_3d_prediction")
    mrl = _script("mrl_prediction")
    commands = []
    cwds = []
    envs = []

    def fake_run(cmd, **kwargs):
        commands.append(cmd)
        cwds.append(kwargs.get("cwd"))
        envs.append(kwargs.get("env"))
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(embedding, "get_repo_script_path", lambda: tmp_path / "extract_embedding.py")
    monkeypatch.setattr(ss, "get_repo_script_path", lambda: tmp_path / "predict_ss_rna.py")
    monkeypatch.setattr(closeness, "get_repo_script_path", lambda: tmp_path / "predict_3d_clossness.py")
    monkeypatch.setattr(mrl, "get_repo_script_path", lambda: tmp_path / "predict_MRL.py")
    legacy_python = str(tmp_path / "legacy" / "python")
    Path(legacy_python).parent.mkdir()
    Path(legacy_python).write_text("#!/bin/bash\n")
    Path(legacy_python).chmod(0o755)
    monkeypatch.setenv("ERNIERNA_MODEL_PYTHON", legacy_python)

    input_file = tmp_path / "seqs.fasta"
    input_file.write_text(">seq\nACGU\n")
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    model = tmp_path / "model.pt"
    model.write_bytes(b"x")
    scaler = tmp_path / "scaler.save"
    scaler.write_bytes(b"x")
    checkpoint_dir = tmp_path / "checkpoints"
    checkpoint_dir.mkdir()
    (checkpoint_dir / "ERNIE-RNA_pretrain.pt").write_bytes(b"x")

    embedding.run_real_prediction(
        input_file,
        output_dir,
        {
            "checkpoint_path": str(checkpoint_dir),
            "model_filename": "ERNIE-RNA_pretrain.pt",
            "device": "cpu",
        },
    )
    ss.run_real_prediction(input_file, output_dir, "bpRNA-1m", "cpu")
    closeness.run_real_prediction(input_file, output_dir, "cpu", False)
    mrl.run_real_prediction(
        input_file,
        output_dir,
        {
            "bert_checkpoint": str(model),
            "mrl_model_checkpoint": str(model),
            "scaler_path": str(scaler),
            "device": "cpu",
            "remap_checkpoint": False,
        },
    )

    embedding_cmd, ss_cmd, closeness_cmd, mrl_cmd = commands
    assert [cmd[0] for cmd in commands] == [legacy_python] * 4
    assert cwds == [str(tmp_path)] * 4
    assert [
        Path(env["PYTHONPATH"].split(os.pathsep)[0]) for env in envs
    ] == [tmp_path] * 4
    assert "--seqs_path" in embedding_cmd and "--save_path" in embedding_cmd
    assert "--ernie_rna_pretrained_checkpoint" in embedding_cmd
    assert embedding_cmd[embedding_cmd.index("--save_path") + 1] == str(output_dir) + "/"
    assert embedding_cmd[embedding_cmd.index("--device") + 1] == "-1"
    assert "--seqs_path" in ss_cmd and "--save_path" in ss_cmd
    assert ss_cmd[ss_cmd.index("--device") + 1] == "-1"
    assert "--input_rna_file" in closeness_cmd and "--output_dir" in closeness_cmd
    assert closeness_cmd[closeness_cmd.index("--device") + 1] == "cpu"
    assert "--data_roots" in mrl_cmd and "--model_root" in mrl_cmd
    assert "--scaler_root" in mrl_cmd
    assert "--input_fasta" not in mrl_cmd and "--model_path" not in mrl_cmd
    assert mrl_cmd[mrl_cmd.index("--device") + 1] == "-1"


def test_real_commands_resolve_relative_inputs(tmp_path, monkeypatch):
    """P2-ERNIERNA-001: relative input paths survive the upstream cwd change."""
    import subprocess

    embedding = _script("rna_embedding_extraction")
    ss = _script("secondary_structure_prediction")
    closeness = _script("closeness_3d_prediction")
    mrl = _script("mrl_prediction")
    commands = []

    def fake_run(cmd, **kwargs):
        commands.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(subprocess, "run", fake_run)
    for module, name in (
        (embedding, "extract_embedding.py"),
        (ss, "predict_ss_rna.py"),
        (closeness, "predict_3d_clossness.py"),
        (mrl, "predict_MRL.py"),
    ):
        monkeypatch.setattr(module, "get_repo_script_path", lambda n=name: tmp_path / n)

    input_file = tmp_path / "seqs.fasta"
    input_file.write_text(">seq\nACGU\n")
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    checkpoint_dir = tmp_path / "checkpoints"
    checkpoint_dir.mkdir()
    model = checkpoint_dir / "ERNIE-RNA_pretrain.pt"
    model.write_bytes(b"x")
    scaler = checkpoint_dir / "scaler.save"
    scaler.write_bytes(b"x")

    embedding.run_real_prediction(
        Path("seqs.fasta"),
        output_dir,
        {"checkpoint_path": "checkpoints", "model_filename": model.name, "device": "cpu"},
    )
    ss.run_real_prediction(Path("seqs.fasta"), output_dir, "bpRNA-1m", "cpu")
    closeness.run_real_prediction(Path("seqs.fasta"), output_dir, "cpu", False)
    mrl.run_real_prediction(
        Path("seqs.fasta"),
        output_dir,
        {
            "bert_checkpoint": "checkpoints/ERNIE-RNA_pretrain.pt",
            "mrl_model_checkpoint": "checkpoints/ERNIE-RNA_pretrain.pt",
            "scaler_path": "checkpoints/scaler.save",
            "device": "cpu",
            "remap_checkpoint": False,
        },
    )

    embedding_cmd, ss_cmd, closeness_cmd, mrl_cmd = commands
    assert Path(embedding_cmd[embedding_cmd.index("--seqs_path") + 1]).is_absolute()
    assert Path(ss_cmd[ss_cmd.index("--seqs_path") + 1]).is_absolute()
    assert Path(closeness_cmd[closeness_cmd.index("--input_rna_file") + 1]).is_absolute()
    assert Path(mrl_cmd[mrl_cmd.index("--data_roots") + 1]).is_absolute()


def test_real_output_globs_match_upstream_filenames(tmp_path, monkeypatch):
    """BUG-ERNIERNA-005: real outputs are discovered by upstream filenames."""
    ss = _script("secondary_structure_prediction")
    closeness = _script("closeness_3d_prediction")
    input_file = tmp_path / "seqs.fasta"
    input_file.write_text(">seq\nACGU\n")
    ss_dir = tmp_path / "ss"
    ss_dir.mkdir()
    (ss_dir / "seq_finetune_prediction.ct").write_text(
        "4 seq_finetune_prediction\n"
    )
    (ss_dir / "seq_zeroshot_prediction.ct").write_text(
        "4 seq_zeroshot_prediction\n"
    )
    monkeypatch.setattr(ss, "run_real_prediction", lambda *args, **kwargs: True)
    ss_result = ss.run_secondary_structure_prediction(
        input_file=input_file,
        output_dir=ss_dir,
        config={"use_mock_mode": False},
    )
    assert ss_result["result"]["prediction_files"]["fine_tuned"]
    assert ss_result["result"]["prediction_files"]["zero_shot"]

    map_dir = tmp_path / "maps"
    map_dir.mkdir()
    np.save(map_dir / "seq_closeness_pred.npy", np.eye(4))
    monkeypatch.setattr(closeness, "run_real_prediction", lambda *args, **kwargs: True)
    closeness_result = closeness.run_closeness_3d_prediction(
        input_file=input_file,
        output_dir=map_dir,
        config={"use_mock_mode": False},
    )
    assert closeness_result["result"]["prediction_files"]["closeness_maps"]


def test_3d_real_prediction_keeps_input_headers(tmp_path, monkeypatch):
    """BUG-ERNIERNA-005: real 3D output remains traceable to input headers."""
    script = _script("closeness_3d_prediction")
    input_file = tmp_path / "seqs.fasta"
    input_file.write_text(">first record\nACGU\n>second/record\nGGCC\n")
    output_dir = tmp_path / "maps"
    output_dir.mkdir()
    commands = []

    def fake_run(cmd, **kwargs):
        commands.append(cmd)
        upstream_input = Path(cmd[cmd.index("--input_rna_file") + 1])
        assert ">first record" in upstream_input.read_text()
        assert ">second/record" in upstream_input.read_text()
        Path(cmd[cmd.index("--output_dir") + 1]).mkdir(exist_ok=True)
        for header in ("first_record", "second_record"):
            np.save(output_dir / f"{header}_closeness_pred.npy", np.eye(4))
        import subprocess
        return subprocess.CompletedProcess(cmd, 0, "", "")

    import subprocess
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(
        script, "get_repo_script_path", lambda: tmp_path / "predict_3d_clossness.py"
    )
    assert script.run_real_prediction(input_file, output_dir, "cpu", False)
    assert len(commands) == 1


def test_3d_real_prediction_preserves_all_plain_text_sequences(tmp_path, monkeypatch):
    """BUG-ERNIERNA-009: 3D upstream input must contain every sequence."""
    script = _script("closeness_3d_prediction")
    input_file = tmp_path / "seqs.txt"
    input_file.write_text("ACGU\nGGCC\n")
    output_dir = tmp_path / "maps"
    output_dir.mkdir()
    seen = []

    def fake_run(cmd, **kwargs):
        upstream_input = Path(cmd[cmd.index("--input_rna_file") + 1])
        seen.append(upstream_input.read_text())
        import subprocess
        return subprocess.CompletedProcess(cmd, 0, "", "")

    import subprocess
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(
        script, "get_repo_script_path", lambda: tmp_path / "predict_3d_clossness.py"
    )
    assert script.run_real_prediction(input_file, output_dir, "cpu", False)
    assert seen[0].count(">") == 2
    assert "ACGU" in seen[0] and "GGCC" in seen[0]


def test_ss_mock_and_real_outputs_share_upstream_names(tmp_path):
    """BUG-ERNIERNA-005/013: mode switches must not change artifact naming."""
    from secondary_structure_prediction import create_mock_predictions

    output_dir = tmp_path / "ss"
    output_dir.mkdir()
    files = create_mock_predictions([("test_seq_1", "ACGU")], output_dir)
    assert files["fine_tuned"] == [str(output_dir / "test_seq_1_finetune_prediction.ct")]
    assert files["zero_shot"] == [str(output_dir / "test_seq_1_zeroshot_prediction.ct")]


def test_embedding_real_outputs_use_requested_destination(tmp_path, monkeypatch):
    """BUG-ERNIERNA-005/009: real embeddings land at the requested output path."""
    embedding = _script("rna_embedding_extraction")
    input_file = tmp_path / "seqs.txt"
    input_file.write_text("ACGU\n")
    checkpoint_dir = tmp_path / "checkpoints"
    checkpoint_dir.mkdir()
    model = checkpoint_dir / "ERNIE-RNA_pretrain.pt"
    model.write_bytes(b"x")
    target = tmp_path / "requested" / "embeddings.npz"
    calls = []

    def fake_real(input_path, output_dir, config):
        calls.append((Path(input_path), Path(output_dir)))
        np.save(Path(output_dir) / "cls_embedding.npy", np.ones((1, 768)))
        np.save(Path(output_dir) / "all_embedding.npy", np.ones((1, 6, 768)))
        np.save(Path(output_dir) / "attnmap.npy", np.ones((1, 12, 6, 6)))
        return True

    monkeypatch.setattr(embedding, "run_real_prediction", fake_real)
    result = embedding.run_rna_embedding_extraction(
        input_file=input_file,
        output_file=target,
        config={
            "checkpoint_path": str(checkpoint_dir),
            "model_filename": model.name,
            "use_mock_mode": False,
            "device": "cpu",
        },
    )
    assert calls[0][0] == input_file
    assert calls[0][1] == target.parent
    assert target.is_file()
    assert result["output_file"] == str(target)


def test_real_checkpoint_paths_are_resolved_before_cwd_change(tmp_path, monkeypatch):
    """BUG-ERNIERNA-005/007: relative checkpoints survive upstream cwd changes."""
    import subprocess

    embedding = _script("rna_embedding_extraction")
    ss = _script("secondary_structure_prediction")
    closeness = _script("closeness_3d_prediction")
    mrl = _script("mrl_prediction")
    work = tmp_path / "project"
    work.mkdir()
    input_file = work / "seqs.fasta"
    input_file.write_text(">seq\nACGU\n")
    output_dir = work / "out"
    output_dir.mkdir()
    checkpoint_dir = work / "checkpoints"
    checkpoint_dir.mkdir()
    model = checkpoint_dir / "ERNIE-RNA_pretrain.pt"
    model.write_bytes(b"x")
    scaler = checkpoint_dir / "scaler.save"
    scaler.write_bytes(b"x")
    commands = []

    def fake_run(cmd, **kwargs):
        commands.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.chdir(work)
    monkeypatch.setattr(subprocess, "run", fake_run)
    for module, script_name in (
        (embedding, "extract_embedding.py"),
        (ss, "predict_ss_rna.py"),
        (closeness, "predict_3d_clossness.py"),
        (mrl, "predict_MRL.py"),
    ):
        monkeypatch.setattr(module, "get_repo_script_path", lambda n=script_name: tmp_path / n)

    embedding.run_real_prediction(
        input_file,
        output_dir,
        {
            "checkpoint_path": "checkpoints",
            "model_filename": model.name,
            "device": "cpu",
        },
    )
    mrl.run_real_prediction(
        input_file,
        output_dir,
        {
            "bert_checkpoint": "checkpoints/ERNIE-RNA_pretrain.pt",
            "mrl_model_checkpoint": "checkpoints/ERNIE-RNA_pretrain.pt",
            "scaler_path": "checkpoints/scaler.save",
            "device": "cpu",
            "remap_checkpoint": False,
        },
    )
    embedding_cmd, mrl_cmd = commands
    embedding_model = embedding_cmd[
        embedding_cmd.index("--ernie_rna_pretrained_checkpoint") + 1
    ]
    assert Path(embedding_model).is_absolute()
    for flag in ("--bert_path", "--model_root", "--scaler_root"):
        assert Path(mrl_cmd[mrl_cmd.index(flag) + 1]).is_absolute()


def test_mrl_remaps_checkpoint_with_legacy_python(tmp_path, monkeypatch):
    """BUG-ERNIERNA-005: MRL checkpoint CUDA device indices are portable."""
    import subprocess

    mrl = _script("mrl_prediction")
    input_file = tmp_path / "seqs.fasta"
    input_file.write_text(">seq\nACGU\n")
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    source = tmp_path / "model.pt"
    source.write_bytes(b"original")
    scaler = tmp_path / "scaler.save"
    scaler.write_bytes(b"x")
    legacy_python = str(tmp_path / "legacy" / "python")
    Path(legacy_python).parent.mkdir()
    Path(legacy_python).write_text("#!/bin/bash\n")
    Path(legacy_python).chmod(0o755)
    calls = []
    remapped_paths = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        if "-c" in cmd:
            remapped = Path(cmd[-1])
            remapped.write_bytes(b"remapped")
            remapped_paths.append(remapped)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setenv("ERNIERNA_MODEL_PYTHON", legacy_python)
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(mrl, "get_repo_script_path", lambda: tmp_path / "predict_MRL.py")
    assert mrl.run_real_prediction(
        input_file,
        output_dir,
        {
            "bert_checkpoint": str(source),
            "mrl_model_checkpoint": str(source),
            "scaler_path": str(scaler),
            "device": "cuda:0",
        },
    )
    assert calls[0][0][0] == legacy_python
    assert calls[0][0][-2] == str(source)
    main_cmd = calls[1][0]
    assert main_cmd[main_cmd.index("--model_root") + 1] == str(remapped_paths[0])
    assert not remapped_paths[0].exists()
