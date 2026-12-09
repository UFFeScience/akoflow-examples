FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir --only-binary=:all: hdp-python==1.1.1 numpy==2.2.6 numba==0.61.2 xarray==2025.6.1 pandas==2.3.3 matplotlib==3.10.8
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
COPY heatwaves.py HDP-LICENSE /app/
