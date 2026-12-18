FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
WORKDIR /app
COPY requirements.txt fetch_upstream.py ./
# CPU-only torch (required by sdv) in its own layer
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.12.1
RUN pip install --no-cache-dir -r requirements.txt
# Upstream code and data pinned by commit, size and SHA-256 (code MIT)
RUN python fetch_upstream.py
COPY study.py ./
