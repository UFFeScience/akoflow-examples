FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation downloads: the iwopy 1.0.0 wheel (SHA-256 checked) and its Python dependencies from PyPI at the versions frozen in /opt/pip-freeze.txt.
RUN printf "iwopy==1.0.0 --hash=sha256:ce6276b2ba6c8a0765dae850c30ed436d4e26c0217eaa70cfe0ea451231911b1\n" > /tmp/p.txt && pip install --no-cache-dir --no-deps --require-hashes -r /tmp/p.txt
RUN pip install --no-cache-dir iwopy==1.0.0 matplotlib==3.11.2 scipy==1.17.1 && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py ./
