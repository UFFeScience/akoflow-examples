FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN apt-get update && apt-get install -y --no-install-recommends git samtools bcftools mafft && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir numpy==2.4.6 pandas==3.1.2 pysam==0.24.1 biopython==1.88 matplotlib==3.11.2
RUN pip install --no-cache-dir git+https://github.com/codemeleon/seqPanther.git@d6ed2e58183efd3ce47517ceb3473b15f3d80a71
WORKDIR /app
COPY study.py ./
