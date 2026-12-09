FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir arviz==1.3.0 arviz-base==1.3.0 arviz-stats==1.3.0 arviz-plots==1.3.0 pandas==2.3.3 xarray==2025.9.0 h5netcdf==1.7.3 h5py==3.14.0 numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.8
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY benchmark.py /app/
