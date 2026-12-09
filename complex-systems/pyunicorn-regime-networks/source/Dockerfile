FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS builder
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*
RUN pip wheel --wheel-dir=/wheels pyunicorn==1.0.0 numpy==2.2.6 scipy==1.15.3 igraph==1.0.0 matplotlib==3.10.8
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
COPY --from=builder /wheels /wheels
RUN pip install --no-index --find-links=/wheels pyunicorn==1.0.0 numpy==2.2.6 scipy==1.15.3 igraph==1.0.0 matplotlib==3.10.8 && rm -rf /wheels
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY benchmark.py /app/
