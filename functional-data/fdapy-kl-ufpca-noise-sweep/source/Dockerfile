FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir FDApy==1.0.3 numpy==1.26.4 matplotlib==3.11.2 scipy==1.17.1 pandas==3.0.6
COPY study.py /app/
