# Step 3: Environment Setup Report

## Python Version Detection
- **Detected Python Version**: 3.9.16 (from ERNIE-RNA environment.yml)
- **Strategy**: Dual environment setup (Python 3.9 < 3.10)

## Environment Configuration

### Main MCP Environment
- **Location**: ./env
- **Python Version**: 3.10.19 (for MCP server compatibility)
- **Package Manager**: mamba (preferred over conda for faster installation)
- **Purpose**: MCP server operations and modern Python compatibility

### Legacy Build Environment
- **Location**: ./env_py39
- **Python Version**: 3.9.16 (matching original ERNIE-RNA requirements)
- **Purpose**: Running ERNIE-RNA library dependencies that require specific Python version

## Dependencies Installed

### Main Environment (./env)
**Core MCP Dependencies:**
- fastmcp=2.14.1 (force reinstalled for clean installation)
- loguru=0.7.3 (logging)
- click=8.3.1 (CLI interface)
- pandas=2.3.3 (data processing)
- numpy=2.2.6 (numerical operations)
- tqdm=4.67.1 (progress bars)

**Supporting Packages:**
- pydantic=2.12.5 (data validation)
- uvicorn=0.40.0 (web server)
- httpx=0.28.1 (HTTP client)
- rich=14.2.0 (terminal formatting)

### Legacy Environment (./env_py39)
**Core ERNIE-RNA Dependencies:**
- python=3.9.16
- pytorch=1.10.0=py3.9_cuda11.3_cudnn8.2.0_0
- torchvision=0.11.0=py39_cu113
- torchaudio=0.10.0=py39_cu113
- cudatoolkit=11.3.1=h9edb442_10

**Scientific Computing Stack:**
- numpy=1.24.3 (compatible version for PyTorch 1.10)
- scipy=1.10.1
- pandas=2.2.1
- scikit-learn=1.3.0
- matplotlib-inline=0.1.6

**ML/NLP Specific:**
- fairseq=0.12.2 (sequence modeling framework)
- hydra-core=1.0.7 (configuration management)
- omegaconf=2.0.6 (config handling)
- tensorboardx=2.6.2.2 (logging)

**Additional Libraries:**
- antlr4-python3-runtime=4.8
- bitarray=2.9.2
- lxml=5.1.0
- protobuf=4.25.3
- sacrebleu=2.4.1
- tqdm=4.66.2

## Activation Commands
```bash
# Main MCP environment (Python 3.10)
mamba activate ./env
# OR for single commands:
mamba run -p ./env python script.py

# Legacy environment (Python 3.9 for ERNIE-RNA)
mamba activate ./env_py39
# OR for single commands:
mamba run -p ./env_py39 python script.py
```

## Verification Status
- ✅ Main environment (./env) functional - all core MCP packages imported successfully
- ✅ Legacy environment (./env_py39) functional - PyTorch 1.10.0 and fairseq working
- ✅ Core imports working in both environments
- ✅ No blocking dependency conflicts
- ✅ CUDA toolkit properly installed for GPU support (optional)

## Installation Summary

**Package Manager Used**: `mamba` (detected and preferred over conda)

**Actual Commands Executed**:
1. `mamba create -p ./env python=3.10 pip -y`
2. `mamba run -p ./env pip install loguru click pandas numpy tqdm`
3. `mamba run -p ./env pip install --force-reinstall --no-cache-dir fastmcp`
4. `mamba env create -f repo/ERNIE-RNA/environment.yml -p ./env_py39 -y`

**Installation Time**: ~15 minutes total (including 2GB download for PyTorch/CUDA)

## Notes and Workarounds

### Successful Configurations
- No major issues encountered during setup
- Both environments coexist without conflicts
- CUDA toolkit installation completed successfully with EULA acceptance
- All pip package dependencies resolved correctly

### Environment Separation Strategy
The dual environment approach works well because:
1. **Main environment** handles all MCP-related functionality with modern Python
2. **Legacy environment** preserves exact ERNIE-RNA dependencies including:
   - Specific PyTorch 1.10.0 version
   - CUDA 11.3 compatibility
   - fairseq framework requirements
   - Scientific computing stack versions

### Performance Notes
- Using mamba significantly improved installation speed vs conda
- Environment creation cached most packages from previous installations
- FastMCP force reinstall ensured clean MCP server functionality

### Potential Issues (None Encountered)
- ✅ No CUDA driver conflicts
- ✅ No PyTorch version incompatibilities
- ✅ No fairseq build failures
- ✅ No MCP dependency conflicts

## File Structure Created
```
./
├── env/                     # Main MCP environment (Python 3.10.19)
│   ├── bin/python -> python3.10
│   ├── lib/python3.10/
│   └── [MCP dependencies]
└── env_py39/                # Legacy ERNIE-RNA environment (Python 3.9.16)
    ├── bin/python -> python3.9
    ├── lib/python3.9/
    └── [ERNIE-RNA dependencies]
```

## Troubleshooting Commands

**Test Main Environment**:
```bash
mamba run -p ./env python -c "import fastmcp; import pandas; print('MCP environment OK')"
```

**Test Legacy Environment**:
```bash
mamba run -p ./env_py39 python -c "import torch; import fairseq; print(f'ERNIE-RNA environment OK - PyTorch {torch.__version__}')"
```

**Check Environment Status**:
```bash
mamba info --envs
ls -la ./env*/bin/python*
```