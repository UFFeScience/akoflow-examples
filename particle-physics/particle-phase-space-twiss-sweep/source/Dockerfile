FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ENV PYTHONHASHSEED=0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl
RUN pip install --no-cache-dir ParticlePhaseSpace==0.8.0 numpy==2.5.5 scipy==1.18.1 pandas==2.3.3 matplotlib==3.11.2 topas2numpy==0.2.0
WORKDIR /app
COPY study.py ./
