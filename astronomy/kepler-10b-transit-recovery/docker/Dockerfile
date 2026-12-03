FROM python:3.11-slim-bookworm@sha256:a83ba18aef0f865b1a4a611c2cf460fe446f2795673bbb9fe43be570439e3b39

ENV MPLBACKEND=Agg \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    NUMEXPR_NUM_THREADS=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY scripts/workflow.py /app/workflow.py
# Separately declared networked input-preparation layer. Downloads NASA Kepler
# MAST long-cadence FITS files for KIC 11904151 (Q2-Q5) and verifies SHA-256,
# target ID, and quarter headers. Scientific activities run offline.
RUN python /app/workflow.py prepare-image-inputs --output /opt/frozen-input
