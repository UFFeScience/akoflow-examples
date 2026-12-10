FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
# Declared image-preparation download: the Mitsuba and Dr.Jit CPU wheels, whose hashes are recorded and then installed.
RUN pip download --no-cache-dir --no-deps -d /tmp/wheels mitsuba==3.7.0 drjit==1.1.0 && (cd /tmp/wheels && sha256sum *) > /opt/wheel-sha256.txt && pip install --no-cache-dir /tmp/wheels/*.whl numpy==2.4.6 matplotlib==3.11.2 && rm -rf /tmp/wheels
WORKDIR /app
COPY study.py ./
