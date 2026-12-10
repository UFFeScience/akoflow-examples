FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl PYTHONPATH=/opt/skyrank
RUN pip install --no-cache-dir numpy==1.24.4 matplotlib==3.7.5 six==1.16.0 colorama==0.4.6 psutil==5.9.8 tabulate==0.9.0 humanize==4.9.0
WORKDIR /app
COPY fetch_sources.py study.py ./
# Declared image-preparation download: SkyRank and its two Git submodules at fixed commits.
RUN python /app/fetch_sources.py /opt/skyrank
