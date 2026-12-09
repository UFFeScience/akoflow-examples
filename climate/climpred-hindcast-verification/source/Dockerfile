FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir climpred==2.6.0 xarray==2025.9.0 xskillscore==0.0.29 cf-xarray==0.10.9 cftime==1.6.5 pandas==2.3.3 numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.8
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY benchmark.py /app/
