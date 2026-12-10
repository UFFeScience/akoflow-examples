FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation download: pinned healpy wheels (HEALPix C++ bundled) and scientific dependencies; resolved versions are recorded.
RUN pip install --no-cache-dir healpy==1.18.1 numpy==2.4.6 scipy==1.17.1 matplotlib==3.11.2 && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py ./
