FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# PASCal (MIT) pinned to a commit of branch Live; the PyPI package named PASCal is a different project.
RUN pip install --no-cache-dir matplotlib==3.7.5 https://github.com/MJCliffe/PASCal/archive/cc3916e39dd6be24e89ca544211eca3b0820a24f.zip
WORKDIR /app
COPY study.py ./
