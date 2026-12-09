FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN pip install --no-cache-dir numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.8 netCDF4==1.7.4 'amescap @ https://codeload.github.com/NASA-Planetary-Science/AmesCAP/tar.gz/50580cb886e3f162caacdde21d2a0d039a172ebc'
ENV MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
COPY mars.py /app/
