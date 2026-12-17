FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONPATH=/opt/ProMCDA-1.0.8
WORKDIR /app
COPY requirements.txt fetch_promcda.py ./
RUN pip install --no-cache-dir -r requirements.txt && python fetch_promcda.py
COPY study.py ./
