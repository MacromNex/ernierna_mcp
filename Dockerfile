FROM condaforge/miniforge3:24.11.3-2

ENV DEBIAN_FRONTEND=noninteractive
WORKDIR /app

# Single env (/app/env): the MCP server, `mamba run -p /app/env python` jobs and the
# bare `python` the scripts use to launch repo/ERNIE-RNA/*.py all resolve here.
# fairseq 0.12.2 has no cp310 wheel, so it is compiled (needs compilers, torch,
# cython at build time, and pip<24.1 for omegaconf 2.0.6 metadata).
RUN mamba create -y -p /app/env -c conda-forge python=3.10 "pip<24.1" gcc=11 gxx=11 \
    && mamba clean -afy
RUN /app/env/bin/pip install --no-cache-dir \
      torch==2.0.1 torchaudio==2.0.2 --index-url https://download.pytorch.org/whl/cu118
RUN PATH=/app/env/bin:$PATH /app/env/bin/pip install --no-cache-dir \
      "numpy<2" cython==3.0.9 \
    && PATH=/app/env/bin:$PATH /app/env/bin/pip install --no-cache-dir --no-build-isolation \
      fairseq==0.12.2 hydra-core==1.0.7 omegaconf==2.0.6
RUN /app/env/bin/pip install --no-cache-dir \
      fastmcp==2.14.1 "mcp<2" pydantic-settings loguru "numpy<2" \
      pandas scipy scikit-learn joblib matplotlib tqdm \
    && /app/env/bin/python -c "import fairseq, torch, fastmcp; print(fairseq.__version__, torch.__version__)"

# ERNIE-RNA source at the pinned commit
ARG ERNIE_COMMIT=43bc06de1088ed03ffd7de918ad4b2c2a3346a43
RUN for i in 1 2 3; do git clone https://github.com/Bruce-ywj/ERNIE-RNA /app/repo/ERNIE-RNA && break || (rm -rf /app/repo/ERNIE-RNA; sleep 5); done \
    && git -C /app/repo/ERNIE-RNA checkout ${ERNIE_COMMIT} \
    && rm -rf /app/repo/ERNIE-RNA/.git

# Bake all ERNIE-RNA checkpoints (~4.1 GB, authors' Google Drive) at the paths
# the repo scripts default to (./checkpoint/... relative to repo/ERNIE-RNA).
ARG GD="https://drive.usercontent.google.com/download?export=download&confirm=t&id="
RUN set -e; cd /app/repo/ERNIE-RNA/checkpoint; \
    get() { for i in 1 2 3; do wget -q -O "$2" "${GD}$1" && break || sleep 10; done; \
            python3 -c "import sys;d=open(sys.argv[1],'rb').read(2);sys.exit(0 if d==b'PK' else 1)" "$2"; }; \
    get 1CmNxJxgjDhRoBdlDODFFjDNNzJMHVzmO ERNIE-RNA_checkpoint/ERNIE-RNA_pretrain.pt; \
    get 1YQ-FJXFnP0BzW-gJZGohHFlRCKM-jO5b ERNIE-RNA_3d_clossness_checkpoint/ERNIE-RNA_3D_closeness_attnmap_dp16_finetuned.pt; \
    get 1YuI1oToq0b70hV5H7wgZ-FaObaxClHlf ERNIE-RNA_UTR_MRL_checkpoint/ERNIE-RNA-UTR_ML_CNN_checkpoint.pt; \
    S=ERNIE-RNA_ss_prediction_checkpoint; \
    get 1tvoHc66uQ796mqlbKgJrl-MiRPQGylR5 $S/ERNIE-RNA_attn-map_ss_prediction_bpRNA-1m_checkpoint.pt; \
    get 1ii6XDkAsfVC--ZN2o3uiOcF5j9TTcvm7 $S/ERNIE-RNA_attn-map_frozen_ss_prediction_bpRNA-1m_checkpoint.pt; \
    get 1_0skCEMLWPxslnneDskTxgfBwkWlhZBe $S/ERNIE-RNA_attn-map_ss_prediction_RIVAS_checkpoint.pt; \
    get 1CRuc1mo2wqfKxbv9UTlaXMWBZjuBAxDE $S/ERNIE-RNA_attn-map_ss_prediction_RNA3DB_checkpoint.pt; \
    get 1uyJJ48BG4Kw-D8tdSbH-K85i5qrqvSFm $S/ERNIE-RNA_attn-map_ss_prediction_RNAStralign_checkpoint.pt; \
    get 1BQbXYXAQYpjm432zwJ_WoQHbivs093tx $S/ERNIE-RNA_attn-map_ss_prediction_bpRNA-1m-all_and_RNAStralign_checkpoint.pt; \
    ls -la */*.pt; chmod -R a+rX /app/repo

COPY --chmod=a+rX src/ ./src/
COPY --chmod=a+rX scripts/ ./scripts/
COPY --chmod=a+rX configs/ ./configs/
COPY --chmod=a+rX examples/ ./examples/

RUN mkdir -p /app/jobs /app/results /app/tmp \
    && chmod a+rwx /app/jobs /app/results /app/tmp

ENV HOME=/tmp \
    PYTHONUNBUFFERED=1 \
    MPLCONFIGDIR=/tmp/matplotlib \
    NUMBA_CACHE_DIR=/tmp/numba_cache \
    TORCHINDUCTOR_CACHE_DIR=/tmp/torch_cache \
    PATH=/app/env/bin:$PATH
ENTRYPOINT []
CMD ["/app/env/bin/python", "src/server.py"]
