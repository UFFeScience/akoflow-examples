FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 TOKENIZERS_PARALLELISM=false
WORKDIR /app
# CPU-only torch in its own layer (no CUDA wheels), so requirement edits do not re-download it
RUN pip install --no-cache-dir torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# turftopic 0.33.1 (MIT), wheel verified against the PyPI SHA-256 recorded in issue #1417
RUN pip download --no-cache-dir --no-deps --only-binary=:all: turftopic==0.33.1 -d /tmp/whl \
 && echo "b143180e0f1233a45804778a600325aa4d07245fe328973208878a5b18c39482  /tmp/whl/turftopic-0.33.1-py3-none-any.whl" | sha256sum -c - \
 && pip install --no-cache-dir --no-deps /tmp/whl/turftopic-0.33.1-py3-none-any.whl && rm -rf /tmp/whl && pip check \
 && python -c "import turftopic, torch; from turftopic import KeyNMF, SemanticSignalSeparation, GMM; print(torch.__version__)"
COPY study.py ./
