FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation downloads: the simupy 1.1.2 wheel (SHA-256 checked) and Python dependencies from PyPI at the versions frozen in /opt/pip-freeze.txt.
RUN printf "simupy==1.1.2 --hash=sha256:7a6bed0ce7dc4e043b9ceb3ee823b7e4692afe56e1b6c2d63d008c63fc9878ae\n" > /tmp/p.txt && pip install --no-cache-dir --no-deps --require-hashes -r /tmp/p.txt
RUN pip install --no-cache-dir numpy==1.26.4 scipy==1.13.1 matplotlib==3.9.2 && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py ./
