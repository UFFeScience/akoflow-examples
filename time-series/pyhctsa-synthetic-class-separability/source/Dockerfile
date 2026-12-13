FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation downloads: the pyhctsa 2.0.0 wheel (SHA-256 checked) and its Python dependencies, scikit-learn and matplotlib from PyPI, frozen in /opt/pip-freeze.txt.
RUN printf "pyhctsa==2.0.0 --hash=sha256:db238f130b956ef112c1fbb9e41d2dfeb856a1e277bdf2b14e7d448d8bb64c4a\n" > /tmp/p.txt && pip install --no-cache-dir --no-deps --require-hashes -r /tmp/p.txt
RUN pip install --no-cache-dir pyhctsa==2.0.0 scikit-learn==1.9.1 matplotlib==3.11.2 && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py feature_subset.yaml ./
