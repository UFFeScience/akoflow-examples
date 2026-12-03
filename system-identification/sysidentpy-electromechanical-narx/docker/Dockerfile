FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

ENV MPLBACKEND=Agg \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY scripts/workflow.py /app/workflow.py
# Separately declared networked input-preparation layer: downloads the two generator CSVs
# from sysidentpy-data at a pinned commit and verifies SHA-256. Activities run offline.
RUN python /app/workflow.py prepare-image-inputs --output /opt/frozen-input
