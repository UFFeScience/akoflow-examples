FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir --only-binary=:all: aiphoria==1.1.1 numpy==2.2.6 pandas==2.3.3 scipy==1.15.3 matplotlib==3.10.8 openpyxl==3.1.5
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY stocks.py AIPHORIA-LICENSE /app/
