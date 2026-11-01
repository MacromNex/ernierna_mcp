# ERNIE-RNA MCP Acceptance Status

- Status: local acceptance pass
- Last verified: `2026-11-02`
- Branch: `fix/ernierna-audit-p0p1`
- MCP tools: `17`
- Regression: `50 passed` in `tests/test_audit_regressions.py`
- Real-model acceptance: PASS for all four public model paths
- Delivery: local only; no push or tag

## Verified Paths

- Control environment startup and MCP tool discovery.
- Embedding responses through the FastMCP transport for `cls`, `sequence`, and
  `attention` modes. Embedding arrays remain in the requested NPZ artifact and
  the MCP payload contains JSON-safe metadata.
- Real GPU inference for embedding, secondary structure, 3D closeness, and MRL.
- README script examples and the real-mode batch loop.
- Claude registration, connection listing, discovery, and documented example
  prompts.
- FastMCP config generation with Python 3.10, `requirements.lock`, and the
  legacy model/job interpreter environment variables. The FastMCP Claude
  installer still requires `uv` on `PATH`.

## Remaining Marked Limitations

- Gemini interactive/headless MCP verification remains `PARTIAL`.
- RNAstructureWeb was an auxiliary structural comparison only; it is not an
  ERNIE-RNA oracle and must not be used as scientific equivalence evidence.

The audit evidence and hashes are maintained outside the repository under
`/data1024/macromnex/evidence/ernierna_mcp/artifacts/`.
