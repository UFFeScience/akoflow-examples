FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation downloads: the pyradiosky 1.1.3 wheel (SHA-256 checked) and its Python dependencies from PyPI at the versions frozen in /opt/pip-freeze.txt.
RUN printf "pyradiosky==1.1.3 --hash=sha256:1bb1253fd0b50b1d2c12f2653513724a13c64a12dfa45cc842a69cc70df862c8\n" > /tmp/p.txt && pip install --no-cache-dir --no-deps --require-hashes -r /tmp/p.txt
RUN pip install --no-cache-dir pyradiosky==1.1.3 matplotlib==3.11.2 && pip freeze > /opt/pip-freeze.txt
WORKDIR /app
COPY study.py ./
