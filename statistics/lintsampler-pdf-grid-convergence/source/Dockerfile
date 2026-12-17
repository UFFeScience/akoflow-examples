FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir numpy==1.26.4 scipy==1.11.4 matplotlib==3.7.5 lintsampler==1.0.1 contourpy==1.3.3 cycler==0.12.1 fonttools==4.69.1 kiwisolver==1.5.1 packaging==26.4 pillow==13.0.0 pyparsing==3.3.4 python-dateutil==4.0.0 tzdata==2026.6
WORKDIR /app
COPY study.py ./
