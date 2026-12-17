FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir "numpy==1.26.4" "scipy==1.13.1" "scikit-learn==1.5.2" "matplotlib==3.8.4"
RUN pip install --no-cache-dir "lxml==5.3.0" "beautifulsoup4==4.12.3" "mwparserfromhell==0.6.6"
WORKDIR /app
COPY fetch.py ./
RUN python fetch.py upstream
RUN python fetch.py dump
COPY study.py ./
