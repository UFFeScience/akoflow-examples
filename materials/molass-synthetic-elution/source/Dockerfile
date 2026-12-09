FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 MPLBACKEND=Agg
RUN pip install --no-cache-dir molass==1.4.1 numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.3
COPY study.py /app/study.py
