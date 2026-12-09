FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg
RUN pip install --no-cache-dir temfpy==0.3.3 physics-tenpy==1.1.0 numpy==2.2.6 scipy==1.15.3 matplotlib==3.10.1
COPY study.py /app/study.py
