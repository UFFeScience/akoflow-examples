FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation download: the pinned wfdb 6.2.0 wheel (SHA-256 checked) and its Python dependencies from PyPI.
RUN printf "wfdb==6.2.0 --hash=sha256:90cac983d1cd63378fe81130006152c5dd2a0c4b5d1ed11c9aefd4690bdd3a48\n" > /tmp/wfdb.txt \
 && pip install --no-cache-dir --no-deps --require-hashes -r /tmp/wfdb.txt \
 && pip install --no-cache-dir wfdb==6.2.0 && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py ./
