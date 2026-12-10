FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir numpy==2.4.6 pandas==3.1.2 matplotlib==3.11.2
WORKDIR /app
COPY fetch_data.py study.py ./
# Declared image-preparation download: the public SDWPF CSV, verified by size and MD5.
RUN python /app/fetch_data.py /opt/data
