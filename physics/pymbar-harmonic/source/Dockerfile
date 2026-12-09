FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir pymbar==4.0.3 numpy==1.26.4 matplotlib==3.10.8
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY harmonic.py /app/
