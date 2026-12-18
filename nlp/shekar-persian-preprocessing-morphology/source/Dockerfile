FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
COPY requirements.txt ./
# shekar 1.8.0 (MIT) and pinned dependencies; only rule-based offline components are used (no ONNX model downloads)
RUN pip install --no-cache-dir -r requirements.txt && pip check \
 && python -c "import shekar; from shekar import Normalizer, Lemmatizer; print(Normalizer()('ك'))"
COPY study.py ./
